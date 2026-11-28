import Foundation

/// `CoStarService` over the backend's REST API and WebSocket (backend/API.md §3, §4).
struct RemoteCoStarService: CoStarService {
    static let defaultBaseURL = URL(string: "https://co-star.tech")!

    let baseURL: URL
    /// This phone's random id; the backend has no accounts.
    let deviceID: String
    var password: String?
    var urlSession: URLSession = .shared
    var pollInterval: Duration = .milliseconds(1_500)
    var scoringTimeout: Duration = .seconds(90)

    init(baseURL: URL, deviceID: String) {
        self.baseURL = baseURL
        self.deviceID = deviceID
    }

    /// Reads `backendURL` (the launch argument `-backendURL http://my-mac.local:8100` sets it and it is remembered) and keeps a device id.
    init(defaults: UserDefaults = .standard) {
        let address = defaults.string(forKey: "backendURL")
        // A launch argument is gone on the next start from the home screen, so keep it.
        if let address { defaults.set(address, forKey: "backendURL") }
        let url = address.flatMap(URL.init(string:))
        if let id = defaults.string(forKey: "deviceID") {
            deviceID = id
        } else {
            deviceID = UUID().uuidString
            defaults.set(deviceID, forKey: "deviceID")
        }
        baseURL = url ?? Self.defaultBaseURL
    }

    func overview() async throws -> Overview {
        try await get("v1/overview")
    }

    func sessions() async throws -> [SessionSummary] {
        try await get("v1/sessions")
    }

    func practiceCase() async throws -> PatientCase {
        try await get("v1/cases/next")
    }

    func practiceCases() async throws -> [PatientCase] {
        try await get("v1/cases")
    }

    func portraitURL(path: String?) -> URL? {
        guard let path else { return nil }
        return URL(string: path, relativeTo: baseURL)?.absoluteURL
    }

    func debriefTopics(for sessionID: SessionID) async throws -> [DebriefTopic] {
        try await get("v1/sessions/\(sessionID)/debrief-topics")
    }

    /// 202 means the score is still being made, so this polls until 200 or `scoringTimeout`.
    func feedback(for sessionID: SessionID) async throws -> Feedback {
        let deadline = ContinuousClock.now + scoringTimeout
        while true {
            let (data, status) = try await send(request(path: "v1/sessions/\(sessionID)/feedback"))
            if status != 202 { return try Self.decode(Feedback.self, from: data) }
            guard ContinuousClock.now + pollInterval < deadline else { throw CoStarServiceError.timedOut }
            try await Task.sleep(for: pollInterval)
        }
    }

    func createSession(role: Role, partner: PartnerKind, caseID: PatientCase.ID) async throws -> SessionStart {
        try await post("v1/sessions", body: ["role": role.rawValue, "partner": partner.rawValue, "caseId": caseID])
    }

    func joinSession(code: PairingCode) async throws -> SessionStart {
        try await post("v1/sessions/join", body: ["code": code.digits])
    }

    func liveTransport(for sessionID: SessionID, role: Role) -> any LiveTransport {
        WebSocketTransport(url: webSocketURL(for: sessionID, role: role), authorization: password.map(Self.authorizationHeader))
    }

    func webSocketURL(for sessionID: SessionID, role: Role) -> URL {
        var components = URLComponents(url: baseURL.appending(path: "v1/sessions/\(sessionID)/ws"), resolvingAgainstBaseURL: false)!
        components.scheme = components.scheme == "https" ? "wss" : "ws"
        components.queryItems = [URLQueryItem(name: "device", value: deviceID), URLQueryItem(name: "role", value: role.rawValue)]
        return components.url!
    }

    /// UTF-8 Basic auth supports the shared tester password without putting it in a URL.
    static func authorizationHeader(password: String) -> String {
        "Basic " + Data("tester:\(password)".utf8).base64EncodedString()
    }

    func verifyAccess(password: String) async throws {
        var request = request(path: "v1/auth")
        request.setValue(Self.authorizationHeader(password: password), forHTTPHeaderField: "Authorization")
        _ = try await send(request)
    }

    // MARK: HTTP

    private func get<T: Decodable>(_ path: String) async throws -> T {
        let (data, _) = try await send(request(path: path))
        return try Self.decode(T.self, from: data)
    }

    private func post<T: Decodable>(_ path: String, body: [String: String]) async throws -> T {
        var request = request(path: path)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try JSONEncoder().encode(body)
        let (data, _) = try await send(request)
        return try Self.decode(T.self, from: data)
    }

    private func request(path: String) -> URLRequest {
        var request = URLRequest(url: baseURL.appending(path: path))
        request.setValue(deviceID, forHTTPHeaderField: "X-Device-ID")
        if let password { request.setValue(Self.authorizationHeader(password: password), forHTTPHeaderField: "Authorization") }
        request.timeoutInterval = 15
        return request
    }

    /// Returns the body and status of a 2xx response; maps 404 and 409 to service errors.
    private func send(_ request: URLRequest) async throws -> (Data, Int) {
        let (data, response) = try await urlSession.data(for: request)
        let status = (response as? HTTPURLResponse)?.statusCode ?? 0
        switch status {
        case 200..<300: return (data, status)
        case 404: throw CoStarServiceError.notFound
        case 409: throw CoStarServiceError.conflict(Self.detail(in: data) ?? "")
        default: throw CoStarServiceError.badStatus(status)
        }
    }

    // MARK: JSON

    /// The `detail` of an error body (API.md §3).
    private static func detail(in data: Data) -> String? {
        struct ErrorBody: Decodable { let detail: String }
        return try? JSONDecoder().decode(ErrorBody.self, from: data).detail
    }

    static func decode<T: Decodable>(_ type: T.Type, from data: Data) throws -> T {
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .custom { decoder in
            let text = try decoder.singleValueContainer().decode(String.self)
            guard let date = practiceDate(from: text) else {
                throw DecodingError.dataCorrupted(.init(codingPath: decoder.codingPath, debugDescription: "Expected YYYY-MM-DD, got \(text)"))
            }
            return date
        }
        return try decoder.decode(type, from: data)
    }

    /// "2026-11-28" as local midnight, like `SampleData.dailyPractice`, so the heatmap's day buckets line up.
    static func practiceDate(from text: String) -> Date? {
        let parts = text.split(separator: "-").compactMap { Int($0) }
        guard parts.count == 3 else { return nil }
        return Calendar(identifier: .gregorian).date(from: DateComponents(year: parts[0], month: parts[1], day: parts[2]))
    }
}
