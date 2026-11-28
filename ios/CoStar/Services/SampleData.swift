import Foundation

/// All sample content from the design artboards (docs/design), typed. Strings are display-ready, quotes included.
enum SampleData {

    // MARK: Case

    static let thomas = PatientCase(
        id: "thomas-58-chest-tightness",
        name: "Thomas",
        age: 58,
        initials: "TB",
        caseType: "History taking",
        lengthMinutes: 10,
        chiefComplaint: "Chest tightness",
        keyFacts: ["Since 2 weeks, on stairs", "Smoker, high BP"],
        playAs: "Downplays",
        background: [
            CaseFact(label: "Why now", value: "Wife made you come"),
            CaseFact(label: "Smoking, truth", value: "20 a day, 30 years"),
            CaseFact(label: "Smoking, you say", value: "A few times a week"),
            CaseFact(label: "Blood pressure", value: "Tablets, often forgotten"),
            CaseFact(label: "Family", value: "Father, heart attack"),
            CaseFact(label: "Home", value: "Lives with wife"),
        ],
        howToAct: [
            ActingCue(behaviour: "Admit things only when pushed"),
            ActingCue(behaviour: "Short, vague answers", trait: .openness, level: .low),
            ActingCue(behaviour: "Unsure about tablets", trait: .conscientiousness, level: .low),
            ActingCue(behaviour: "Chatty about work", trait: .extraversion, level: .medium),
            ActingCue(behaviour: "Polite, never argues", trait: .agreeableness, level: .high),
            ActingCue(behaviour: "Shrugs off, glances away", trait: .neuroticism, level: .high, isHidden: true),
        ],
        reasonForVisit: "“Just a bit tired lately.”",
        painFacts: [
            CaseFact(label: "Since", value: "2 weeks"),
            CaseFact(label: "Pain", value: "7/10"),
            CaseFact(label: "Trigger", value: "Stairs"),
        ],
        painLocation: "Pain in the centre of the chest",
        profileTags: ["Smoker", "High BP", "Forgets tablets", "Wife made him come"],
        liveCues: [
            LiveCue(topic: "Smoking", keyword: "A few times a week"),
            LiveCue(topic: "Medication", keyword: "Sometimes forget"),
            LiveCue(topic: "Breathless?", keyword: "Only on stairs"),
            LiveCue(topic: "Why now?", keyword: "Wife insisted"),
        ]
    )

    // MARK: Simulation timing

    static let cueInterval: Duration = .seconds(8)
    static let pairingDelay: Duration = .seconds(3)
    /// Time between two simulated live transcript turns on the doctor phone.
    static let turnInterval: Duration = .seconds(4)
    static let pairingCode = PairingCode(digits: "482913")
    /// Elapsed time the live artboards show (03:15); the app itself starts at 00:00. Use in previews.
    static let previewLiveElapsedSeconds = 195
    /// Listening clock the debrief artboard shows (2:14). Use in previews.
    static let previewDebriefElapsedSeconds = 134

    // MARK: Overview

    static let overview = Overview(
        lastScore: 21,
        maxScore: ScoreCategory.totalMaxScore,
        streakDays: 6,
        periods: [
            ScorePeriod(kind: .twoWeeks, deltas: [
                CategoryDelta(category: .history, from: 6, to: 7, max: 10),
                CategoryDelta(category: .empathy, from: 1, to: 3, max: 5),
                CategoryDelta(category: .structure, from: 3, to: 4, max: 5),
                CategoryDelta(category: .verbal, from: 3, to: 4, max: 5),
                CategoryDelta(category: .nonVerbal, from: 3, to: 3, max: 5),
            ]),
            ScorePeriod(kind: .sixMonths, deltas: [
                CategoryDelta(category: .history, from: 5, to: 7, max: 10),
                CategoryDelta(category: .empathy, from: 1, to: 3, max: 5),
                CategoryDelta(category: .structure, from: 3, to: 4, max: 5),
                CategoryDelta(category: .verbal, from: 3, to: 4, max: 5),
                CategoryDelta(category: .nonVerbal, from: 2, to: 3, max: 5),
            ]),
        ],
        dailyPractice: dailyPractice
    )

    /// First day of the practice heatmap (a Monday); the last entry is Nov 28, 2026 ("today" in the design).
    static let practiceStartDate: Date = {
        let calendar = Calendar(identifier: .gregorian)
        return calendar.date(from: DateComponents(year: 2026, month: 6, day: 8))!
    }()

    /// Sessions per day from Jun 8 to Nov 28, 2026, one week (Mon–Sun) per line.
    static let dailySessionCounts: [Int] = [
        0, 0, 0, 0, 0, 0, 0,
        0, 0, 0, 1, 2, 0, 0,
        2, 0, 0, 0, 1, 0, 1,
        0, 0, 2, 0, 0, 0, 0,
        0, 1, 0, 0, 0, 0, 0,
        0, 0, 1, 2, 0, 0, 0,
        0, 0, 0, 1, 0, 2, 0,
        0, 3, 3, 1, 0, 2, 0,
        1, 0, 2, 0, 2, 2, 3,
        0, 0, 0, 0, 0, 4, 0,
        0, 1, 2, 0, 0, 0, 1,
        1, 2, 1, 0, 1, 0, 2,
        2, 0, 0, 0, 0, 0, 1,
        1, 0, 1, 3, 0, 2, 0,
        0, 1, 2, 0, 3, 2, 0,
        0, 1, 0, 0, 2, 0, 0,
        0, 1, 0, 2, 1, 1, 2,
        0, 1, 0, 0, 0, 0, 0,
        1, 0, 1, 0, 0, 3, 1,
        0, 1, 2, 1, 0, 0, 0,
        0, 0, 3, 1, 0, 4, 2,
        2, 0, 1, 0, 3, 1, 0,
        0, 3, 0, 2, 0, 4, 1,
        2, 3, 4, 2, 1, 1, 0,
        1, 1, 2, 1, 3, 3,
    ]

    static let dailyPractice: [DailyPractice] = {
        let calendar = Calendar(identifier: .gregorian)
        return dailySessionCounts.enumerated().map { offset, count in
            DailyPractice(date: calendar.date(byAdding: .day, value: offset, to: practiceStartDate)!, sessions: count)
        }
    }()

    // MARK: Sessions

    static let latestSessionID: SessionID = "session-thomas-today"

    static let sessions: [SessionSummary] = [
        SessionSummary(id: latestSessionID, patientName: "Thomas", patientAge: 58, role: .doctor,
                       subtitle: "Chest tightness", isSubtitleHighlighted: false, points: 21, dateLabel: "Today"),
        SessionSummary(id: "session-maria-tue", patientName: "Maria", patientAge: 34, role: .patient,
                       subtitle: "Partner missed: sudden onset", isSubtitleHighlighted: true, points: 19, dateLabel: "Partner · Tue"),
        SessionSummary(id: "session-klaus-nov20", patientName: "Klaus", patientAge: 67, role: .doctor,
                       subtitle: "Back pain", isSubtitleHighlighted: false, points: 18, dateLabel: "Nov 20"),
    ]

    // MARK: Debrief

    static let debriefTopics: [DebriefTopic] = [
        DebriefTopic(id: "felt", name: "How did it feel?", category: .empathy, isDone: true),
        DebriefTopic(id: "missed", name: "What was missed?", category: .history, isDone: false),
        DebriefTopic(id: "next", name: "What to change?", category: .structure, isDone: false),
    ]

    // MARK: Feedback

    static let thomasFeedback = feedback(for: latestSessionID)

    /// The design only has feedback for the Thomas case; the sample service uses it for every Thomas session.
    static func feedback(for sessionID: SessionID) -> Feedback {
        Feedback(
            sessionID: sessionID,
            patientCase: thomas,
            checklist: [
                ChecklistItem("Location", .ok),
                ChecklistItem("Character", .ok),
                ChecklistItem("Severity", .ok),
                ChecklistItem("Since", .ok),
                ChecklistItem("Trigger", .ok),
                ChecklistItem("Radiation", .missed, studentAnswer: "“Forgot.”", tip: "Arm or jaw pain points to angina."),
                ChecklistItem("Why now", .missed, tip: "His wife made him come. Ask why."),
                ChecklistItem("Conditions", .ok),
                ChecklistItem("Medication", .ok),
                ChecklistItem("Allergies", .skipped, studentAnswer: "“No drugs planned yet.”", tip: "Fair. Ask before prescribing."),
                ChecklistItem("Operations", .skipped, studentAnswer: "“Not relevant now.”", tip: "Fair."),
                ChecklistItem("Smoking", .missed, finding: "“A few times a week”", studentAnswer: "“Took his word.”", tip: "He downplays. Ask pack-years."),
                ChecklistItem("Alcohol", .ok),
                ChecklistItem("Exercise", .ok),
                ChecklistItem("Breathing", .missed, tip: "Breathless on the stairs?"),
                ChecklistItem("Sleep, weight", .skipped, studentAnswer: "“No time.”", tip: "Fine. Weight loss if time allows."),
                ChecklistItem("Family", .ok),
                ChecklistItem("Home", .ok),
            ],
            communication: [
                CommunicationRating(category: .empathy, score: 3, good: "Let him finish",
                                    bad: "Missed “my wife made me come”", quote: "Patient: “I wanted to be asked why.”"),
                CommunicationRating(category: .structure, score: 4, good: "Open, then closed questions",
                                    bad: "No summary at the end", quote: nil),
                CommunicationRating(category: .verbal, score: 4, good: "Short, clear questions",
                                    bad: "“Dyspnoea” not explained", quote: nil),
                CommunicationRating(category: .nonVerbal, score: 3, good: "Calm pace",
                                    bad: "Interrupted twice", quote: nil),
            ],
            summary: "Starting with open questions got Thomas talking. Next time, don't take his answers at face value: ask how much he smokes.",
            strength: "Open questions first",
            nextTime: "Ask how much he smokes",
            changeSinceLast: 2,
            sources: [
                ScoringSource(area: "History", basis: "AMBOSS history checklist"),
                ScoringSource(area: "Communication", basis: "OSCE global rating, Heidelberg"),
            ],
            transcript: thomasTranscript
        )
    }

    /// Matches the Thomas feedback: open start, no radiation or "why now", smoking taken at face value.
    static let thomasTranscript: [TranscriptTurn] = [
        TranscriptTurn(id: 1, speaker: .doctor, seconds: 2, text: "Hello, I'm the doctor today. What brings you in?"),
        TranscriptTurn(id: 2, speaker: .patient, seconds: 6, text: "Just a bit tired lately."),
        TranscriptTurn(id: 3, speaker: .doctor, seconds: 10, text: "Tell me more about that."),
        TranscriptTurn(id: 4, speaker: .patient, seconds: 13, text: "Well, there's this tightness in my chest. On the stairs, mostly."),
        TranscriptTurn(id: 5, speaker: .doctor, seconds: 20, text: "Where exactly do you feel it?"),
        TranscriptTurn(id: 6, speaker: .patient, seconds: 23, text: "Here, in the middle."),
        TranscriptTurn(id: 7, speaker: .doctor, seconds: 27, text: "How bad is it, from zero to ten?"),
        TranscriptTurn(id: 8, speaker: .patient, seconds: 31, text: "Maybe a seven. It goes away when I stop."),
        TranscriptTurn(id: 9, speaker: .doctor, seconds: 37, text: "Since when do you have it?"),
        TranscriptTurn(id: 10, speaker: .patient, seconds: 40, text: "Two weeks or so. My wife says I should—"),
        TranscriptTurn(id: 11, speaker: .doctor, seconds: 43, text: "Do you have any other conditions?"),
        TranscriptTurn(id: 12, speaker: .patient, seconds: 47, text: "High blood pressure. I have tablets for it."),
        TranscriptTurn(id: 13, speaker: .doctor, seconds: 52, text: "Do you take them every day?"),
        TranscriptTurn(id: 14, speaker: .patient, seconds: 55, text: "Sometimes I forget."),
        TranscriptTurn(id: 15, speaker: .doctor, seconds: 61, text: "Do you smoke?"),
        TranscriptTurn(id: 16, speaker: .patient, seconds: 64, text: "A few times a week."),
        TranscriptTurn(id: 17, speaker: .doctor, seconds: 68, text: "Okay. Any dyspnoea?"),
        TranscriptTurn(id: 18, speaker: .patient, seconds: 72, text: "Any what?"),
        TranscriptTurn(id: 19, speaker: .doctor, seconds: 75, text: "Sorry, let's move on. Does anyone in your family have heart problems?"),
        TranscriptTurn(id: 20, speaker: .patient, seconds: 80, text: "My father had a heart attack."),
        TranscriptTurn(id: 21, speaker: .doctor, seconds: 85, text: "Who do you live with?"),
        TranscriptTurn(id: 22, speaker: .patient, seconds: 88, text: "With my wife. She made me come, actually."),
        TranscriptTurn(id: 23, speaker: .doctor, seconds: 92, text: "Okay. Thank you, that's all for now."),
    ]
}
