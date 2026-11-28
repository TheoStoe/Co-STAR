import Foundation
import Synchronization
import Testing
@testable import CoStar

/// Status handling against canned responses: 202 polling, 404 and 409.
@Suite(.serialized)
struct RemoteServiceHTTPTests {
    private func service(responses: [(Int, String)]) -> RemoteCoStarService {
        StubProtocol.responses.withLock { $0 = responses }
        StubProtocol.requests.withLock { $0 = [] }
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [StubProtocol.self]
        var service = RemoteCoStarService(baseURL: URL(string: "http://localhost:8100")!, deviceID: "dev-1")
        service.urlSession = URLSession(configuration: configuration)
        service.pollInterval = .milliseconds(10)
        service.scoringTimeout = .milliseconds(200)
        return service
    }

    private static let feedbackJSON = """
    {"sessionID":"s1","patientCase":\(RemoteDecodingTests.caseJSON),"checklist":[],"communication":[],
     "summary":"","strength":"","nextTime":"","changeSinceLast":0,"sources":[],"transcript":[]}
    """

    @Test func accessCheckUsesPasswordHeaderWithoutPuttingItInURL() async throws {
        let service = service(responses: [(200, #"{"ok":true}"#)])
        try await service.verifyAccess(password: "test-only-pässword")
        let request = try #require(StubProtocol.requests.withLock { $0.first })
        #expect(request.url?.path == "/v1/auth")
        #expect(request.url?.query == nil)
        #expect(request.value(forHTTPHeaderField: "Authorization") == RemoteCoStarService.authorizationHeader(password: "test-only-pässword"))
    }

    @Test func authenticatedAPICarriesSavedPassword() async throws {
        var service = service(responses: [(200, "[\(RemoteDecodingTests.caseJSON)]")])
        service.password = "test-only-pässword"
        _ = try await service.practiceCases()
        let request = try #require(StubProtocol.requests.withLock { $0.first })
        #expect(request.value(forHTTPHeaderField: "Authorization") == RemoteCoStarService.authorizationHeader(password: "test-only-pässword"))
        let encoded = try #require(request.value(forHTTPHeaderField: "Authorization")?.split(separator: " ").last)
        #expect(Data(base64Encoded: String(encoded)).flatMap { String(data: $0, encoding: .utf8) } == "tester:test-only-pässword")
    }

    @Test func wrongTesterPasswordIsRejected() async {
        let service = service(responses: [(401, #"{"detail":"Testing password required."}"#)])
        await #expect(throws: CoStarServiceError.badStatus(401)) {
            try await service.verifyAccess(password: "wrong")
        }
    }

    @Test func personaListUsesBackendEndpoint() async throws {
        let service = service(responses: [(200, "[\(RemoteDecodingTests.caseJSON)]")])
        let cases = try await service.practiceCases()
        #expect(cases.count == 1)
        #expect(cases.first?.name == "Thomas")
        let request = try #require(StubProtocol.requests.withLock { $0.first })
        #expect(request.url?.path == "/v1/cases")
    }

    @Test func portraitUsesConfiguredBackendOrigin() throws {
        let service = RemoteCoStarService(baseURL: URL(string: "http://192.168.1.20:8100")!, deviceID: "phone")
        #expect(service.portraitURL(path: "/static/personas/thomas-58-chest-tightness.jpg")?.absoluteString ==
                "http://192.168.1.20:8100/static/personas/thomas-58-chest-tightness.jpg")
        #expect(service.portraitURL(path: nil) == nil)
    }

    @Test func feedbackPollsWhileScoring() async throws {
        let service = service(responses: [(202, #"{"status":"scoring"}"#), (202, #"{"status":"scoring"}"#), (200, Self.feedbackJSON)])
        let feedback = try await service.feedback(for: "s1")
        #expect(feedback.sessionID == "s1")
        let requests = StubProtocol.requests.withLock { $0 }
        #expect(requests.count == 3)
        #expect(requests.allSatisfy { $0.value(forHTTPHeaderField: "X-Device-ID") == "dev-1" })
        #expect(requests.first?.url?.path == "/v1/sessions/s1/feedback")
    }

    @Test func feedbackGivesUpAfterTimeout() async {
        let service = service(responses: Array(repeating: (202, #"{"status":"scoring"}"#), count: 100))
        await #expect(throws: CoStarServiceError.timedOut) {
            try await service.feedback(for: "s1")
        }
    }

    @Test func wrongCodeIsNotFound() async {
        let service = service(responses: [(404, #"{"detail":"unknown code"}"#)])
        await #expect(throws: CoStarServiceError.notFound) {
            try await service.joinSession(code: PairingCode(digits: "000000"))
        }
    }

    @Test func secondDoctorIsConflict() async throws {
        let service = service(responses: [(409, #"{"detail":"already joined"}"#)])
        await #expect(throws: CoStarServiceError.conflict("already joined")) {
            try await service.joinSession(code: PairingCode(digits: "482913"))
        }
        let request = try #require(StubProtocol.requests.withLock { $0.first })
        #expect(request.httpMethod == "POST")
        #expect(request.url?.path == "/v1/sessions/join")
    }
}

private final class StubProtocol: URLProtocol {
    static let responses = Mutex<[(Int, String)]>([])
    static let requests = Mutex<[URLRequest]>([])

    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        Self.requests.withLock { $0.append(request) }
        let (status, body) = Self.responses.withLock { $0.isEmpty ? (500, "") : $0.removeFirst() }
        let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: nil, headerFields: nil)!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(body.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}
