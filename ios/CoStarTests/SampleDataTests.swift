import Foundation
import Testing
@testable import CoStar

struct SampleDataTests {
    let thomas = SampleData.thomas

    @Test func caseBasics() {
        #expect(thomas.title == "Thomas, 58")
        #expect(thomas.initials == "TB")
        #expect(thomas.lengthMinutes == 10)
        #expect(thomas.playAs == "Downplays")
        #expect(thomas.background.count == 6)
        #expect(thomas.painFacts.count == 3)
        #expect(thomas.profileTags.count == 4)
    }

    @Test func howToActCoversEveryBigFiveTraitOnce() {
        let traits = thomas.howToAct.compactMap(\.trait)
        #expect(traits == BigFiveTrait.allCases)
        #expect(thomas.howToAct.count == 6)
        #expect(thomas.howToAct.filter(\.isHidden).map(\.trait) == [.neuroticism])
    }

    @Test func liveCuesAreAtMostFiveWords() {
        #expect(thomas.liveCues.count == 4)
        for cue in thomas.liveCues {
            #expect(cue.keyword.split(separator: " ").count <= 5)
        }
    }

    @Test func identifiersAreUnique() {
        #expect(Set(thomas.background.map(\.id)).count == thomas.background.count)
        #expect(Set(thomas.howToAct.map(\.id)).count == thomas.howToAct.count)
        #expect(Set(thomas.liveCues.map(\.id)).count == thomas.liveCues.count)
        #expect(Set(SampleData.sessions.map(\.id)).count == SampleData.sessions.count)
        #expect(Set(SampleData.thomasFeedback.checklist.map(\.id)).count == SampleData.thomasFeedback.checklist.count)
    }

    @Test func pairingCodeFormatting() {
        #expect(SampleData.pairingCode.formatted == "482 913")
    }

    @Test func debriefStartsWithFirstTopicDone() {
        #expect(SampleData.debriefTopics.map(\.isDone) == [true, false, false])
    }

    @Test func feedbackGapsAllHaveTips() {
        let feedback = SampleData.thomasFeedback
        #expect(feedback.gaps.allSatisfy { $0.tip != nil })
        #expect(feedback.communication.map(\.category) == ScoreCategory.communication)
        #expect(feedback.sources.count == 2)
    }

    @Test func elapsedTimeFormatting() {
        #expect(ElapsedTime.format(0) == "00:00")
        #expect(ElapsedTime.format(195) == "03:15")
        #expect(ElapsedTime.format(600) == "10:00")
        #expect(ElapsedTime.format(-5) == "00:00")
    }
}

struct SampleServiceTests {
    let service = SampleCoStarService(cueInterval: .milliseconds(10), pairingDelay: .milliseconds(10))

    @Test func pairingReportsWaitingThenJoined() async {
        var statuses: [PairingStatus] = []
        for await status in service.pairingStatus(for: SampleData.pairingCode) {
            statuses.append(status)
        }
        #expect(statuses == [.waiting, .joined])
    }

    @Test func cuesRotate() async {
        var received: [LiveCue] = []
        for await cue in service.liveCues(for: SampleData.thomas.id) {
            received.append(cue)
            if received.count == 5 { break }
        }
        #expect(received == SampleData.thomas.liveCues + [SampleData.thomas.liveCues[0]])
    }

    @Test func feedbackForOtherCasesIsNotFound() async throws {
        let feedback = try await service.feedback(for: SampleData.latestSessionID)
        #expect(feedback.totalScore == 21)
        await #expect(throws: CoStarServiceError.notFound) {
            try await service.feedback(for: "session-maria-tue")
        }
    }
}
