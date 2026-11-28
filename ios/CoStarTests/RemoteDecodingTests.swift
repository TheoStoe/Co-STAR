import Foundation
import Testing
@testable import CoStar

/// Every REST shape of backend/API.md §3, decoded from JSON written after the contract.
struct RemoteDecodingTests {
    static let caseJSON = """
    {"id":"thomas-58-chest-tightness","name":"Thomas","age":58,"initials":"TB","caseType":"History taking",
     "lengthMinutes":10,"chiefComplaint":"Chest tightness","keyFacts":["Since 2 weeks, on stairs","Smoker, high BP"],
     "playAs":"Downplays","background":[{"label":"Why now","value":"Wife made you come"}],
     "howToAct":[{"behaviour":"Admit things only when pushed","trait":null,"level":null,"isHidden":false},
                 {"behaviour":"Shrugs off, glances away","trait":"neuroticism","level":"high","isHidden":true}],
     "reasonForVisit":"“Just a bit tired lately.”","painFacts":[{"label":"Pain","value":"7/10"}],
     "painLocation":"Pain in the centre of the chest","profileTags":["Smoker","High BP"],
     "liveCues":[{"topic":"Smoking","keyword":"A few times a week"}]}
    """

    private func decode<T: Decodable>(_ type: T.Type, _ json: String) throws -> T {
        try RemoteCoStarService.decode(type, from: Data(json.utf8))
    }

    @Test func patientCase() throws {
        let patientCase = try decode(PatientCase.self, Self.caseJSON)
        #expect(patientCase.title == "Thomas, 58")
        #expect(patientCase.howToAct[0].trait == nil)
        #expect(patientCase.howToAct[1].trait == .neuroticism)
        #expect(patientCase.howToAct[1].level == .high)
        #expect(patientCase.howToAct[1].isHidden)
        #expect(patientCase.liveCues == [LiveCue(topic: "Smoking", keyword: "A few times a week")])
        #expect(patientCase.reasonForVisit == "“Just a bit tired lately.”")
    }

    @Test func createdPartnerSessionHasCode() throws {
        let start = try decode(SessionStart.self, #"{"sessionId":"s1","code":"482913","case":\#(Self.caseJSON)}"#)
        #expect(start.sessionID == "s1")
        #expect(start.code == PairingCode(digits: "482913"))
        #expect(start.patientCase.id == "thomas-58-chest-tightness")
    }

    @Test func createdAISessionHasNoCode() throws {
        let start = try decode(SessionStart.self, #"{"sessionId":"s2","code":null,"case":\#(Self.caseJSON)}"#)
        #expect(start.code == nil)
    }

    @Test func joinedSessionHasNoCodeKey() throws {
        let start = try decode(SessionStart.self, #"{"sessionId":"s3","case":\#(Self.caseJSON)}"#)
        #expect(start.sessionID == "s3")
        #expect(start.code == nil)
    }

    @Test func debriefTopics() throws {
        let topics = try decode([DebriefTopic].self, """
        [{"id":"felt","name":"How did it feel?","category":"empathy","isDone":true},
         {"id":"missed","name":"What was missed?","category":"history","isDone":false},
         {"id":"body","name":"Body language?","category":"nonVerbal","isDone":false}]
        """)
        #expect(topics.map(\.category) == [.empathy, .history, .nonVerbal])
        #expect(topics.map(\.isDone) == [true, false, false])
    }

    @Test func feedback() throws {
        let feedback = try decode(Feedback.self, """
        {"sessionID":"s1","patientCase":\(Self.caseJSON),
         "checklist":[{"name":"Location","status":"ok","finding":null,"studentAnswer":null,"tip":null},
                      {"name":"Smoking","status":"missed","finding":"“A few times a week”","studentAnswer":"“Took his word.”","tip":"Ask pack-years."},
                      {"name":"Allergies","status":"skipped","finding":null,"studentAnswer":"“No drugs planned yet.”","tip":"Fair."}],
         "communication":[{"category":"empathy","score":3,"good":"Let him finish","bad":"Missed it","quote":"Patient: “I wanted to be asked why.”"},
                          {"category":"structure","score":4,"good":"Open, then closed","bad":"No summary","quote":null},
                          {"category":"verbal","score":4,"good":"Short questions","bad":"Jargon","quote":null},
                          {"category":"nonVerbal","score":3,"good":"Calm pace","bad":"Interrupted","quote":null}],
         "summary":"Good start.","strength":"Open questions first","nextTime":"Ask how much he smokes",
         "changeSinceLast":-1,"sources":[{"area":"History","basis":"AMBOSS history checklist"}],
         "transcript":[{"id":0,"speaker":"doctor","seconds":3,"text":"What brings you in?"},
                       {"id":1,"speaker":"patient","seconds":6,"text":"Just a bit tired lately."}]}
        """)
        #expect(feedback.sessionID == "s1")
        #expect(feedback.checklist.map(\.status) == [.ok, .missed, .skipped])
        #expect(feedback.checklist[1].finding == "“A few times a week”")
        #expect(feedback.historyScore == 5)
        #expect(feedback.communicationScore == 14)
        #expect(feedback.changeSinceLast == -1)
        #expect(feedback.communication[1].quote == nil)
        #expect(feedback.patientCase.name == "Thomas")
        #expect(feedback.transcript.map(\.speaker) == [.doctor, .patient])
        #expect(feedback.transcript[1].seconds == 6)
    }

    @Test func sessions() throws {
        let sessions = try decode([SessionSummary].self, """
        [{"id":"a","patientName":"Thomas","patientAge":58,"role":"doctor","subtitle":"Chest tightness",
          "isSubtitleHighlighted":false,"points":21,"dateLabel":"Today"},
         {"id":"b","patientName":"Maria","patientAge":34,"role":"patient","subtitle":"Partner missed: sudden onset",
          "isSubtitleHighlighted":true,"points":19,"dateLabel":"Partner · Tue"}]
        """)
        #expect(sessions.map(\.role) == [.doctor, .patient])
        #expect(sessions[1].title == "Maria, 34")
        #expect(sessions[1].isSubtitleHighlighted)
    }

    @Test func overviewWithLocalPracticeDates() throws {
        let overview = try decode(Overview.self, """
        {"lastScore":21,"maxScore":30,"streakDays":2,
         "periods":[{"kind":"twoWeeks","deltas":[{"category":"history","from":6,"to":7,"max":10}]},
                    {"kind":"sixMonths","deltas":[{"category":"nonVerbal","from":2,"to":3,"max":5}]}],
         "dailyPractice":[{"date":"2026-11-27","sessions":1},{"date":"2026-11-28","sessions":3}]}
        """)
        #expect(overview.period(.twoWeeks)?.totalDelta == 1)
        #expect(overview.period(.sixMonths)?.deltas.first?.category == .nonVerbal)
        let calendar = Calendar(identifier: .gregorian)
        let last = try #require(overview.dailyPractice.last)
        #expect(calendar.dateComponents([.year, .month, .day, .hour], from: last.date) == DateComponents(year: 2026, month: 11, day: 28, hour: 0))
        #expect(last.sessions == 3)
    }

    @Test func badPracticeDateFails() {
        #expect(throws: DecodingError.self) {
            try decode(DailyPractice.self, #"{"date":"28.11.2026","sessions":1}"#)
        }
    }

    @Test func webSocketURLCarriesDeviceAndRole() {
        let service = RemoteCoStarService(baseURL: URL(string: "http://192.168.1.5:8100")!, deviceID: "dev-1")
        let url = service.webSocketURL(for: "s1", role: .patient)
        #expect(url.absoluteString == "ws://192.168.1.5:8100/v1/sessions/s1/ws?device=dev-1&role=patient")
    }

    @Test func defaultsToRemoteHTTPSBackend() throws {
        let suite = "RemoteDecodingTests.remote-\(UUID().uuidString)"
        let defaults = try #require(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let service = RemoteCoStarService(defaults: defaults)
        #expect(service.baseURL.absoluteString == "https://co-star.tech")
        #expect(service.webSocketURL(for: "s1", role: .doctor).scheme == "wss")
        #expect(service.portraitURL(path: "/static/personas/thomas.webp")?.absoluteString == "https://co-star.tech/static/personas/thomas.webp")
    }

    @Test func storesOneDeviceID() throws {
        let defaults = try #require(UserDefaults(suiteName: "RemoteDecodingTests"))
        defaults.removePersistentDomain(forName: "RemoteDecodingTests")
        defaults.set("http://10.0.0.2:8100", forKey: "backendURL")
        let first = RemoteCoStarService(defaults: defaults)
        let second = RemoteCoStarService(defaults: defaults)
        #expect(first.deviceID == second.deviceID)
        #expect(first.baseURL.absoluteString == "http://10.0.0.2:8100")
    }
}
