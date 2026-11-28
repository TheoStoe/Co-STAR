import Foundation
import Synchronization

enum TransportEvent: Sendable, Equatable {
    case text(String)
    case audio(Data)
    case disconnected
}

/// The session's socket. `WebSocketTransport` talks to the backend, `SampleLiveTransport` simulates it.
protocol LiveTransport: Sendable {
    /// Connects (and reconnects) until `close()`; ends after `close()`.
    func events() -> AsyncStream<TransportEvent>
    func send(_ message: ClientMessage)
    /// Safe to call from the audio thread; frames stay in order.
    func send(audio: Data)
    /// Sends what is queued, then disconnects for good.
    func close()
}

/// The WebSocket of API.md §4 with reconnect. Sends go through one queue so audio frames keep their order.
final class WebSocketTransport: LiveTransport {
    private let url: URL
    private let authorization: String?
    private let urlSession: URLSession
    private let outgoing: AsyncStream<URLSessionWebSocketTask.Message>
    private let outgoingContinuation: AsyncStream<URLSessionWebSocketTask.Message>.Continuation
    private let socket = Mutex<URLSessionWebSocketTask?>(nil)
    private let reconnectDelay: Duration

    init(url: URL, authorization: String? = nil, urlSession: URLSession = .shared, reconnectDelay: Duration = .seconds(1)) {
        self.url = url
        self.authorization = authorization
        self.urlSession = urlSession
        self.reconnectDelay = reconnectDelay
        // Old audio is worthless after a stall, so only a few seconds are kept.
        (outgoing, outgoingContinuation) = AsyncStream.makeStream(bufferingPolicy: .bufferingNewest(64))
    }

    func events() -> AsyncStream<TransportEvent> {
        AsyncStream { continuation in
            let receiving = Task {
                while !Task.isCancelled {
                    var request = URLRequest(url: url)
                    if let authorization { request.setValue(authorization, forHTTPHeaderField: "Authorization") }
                    let task = urlSession.webSocketTask(with: request)
                    socket.withLock { $0 = task }
                    task.resume()
                    do {
                        while true {
                            switch try await task.receive() {
                            case .string(let text): continuation.yield(.text(text))
                            case .data(let data): continuation.yield(.audio(data))
                            @unknown default: break
                            }
                        }
                    } catch {
                        task.cancel()
                        guard !Task.isCancelled else { break }
                        continuation.yield(.disconnected)
                        try? await Task.sleep(for: reconnectDelay)
                    }
                }
            }
            let sending = Task {
                for await message in outgoing {
                    // While reconnecting there is no socket; the message is dropped (LiveConnection re-sends phase requests).
                    let task = socket.withLock { $0 }
                    try? await task?.send(message)
                }
                receiving.cancel()
                socket.withLock { $0?.cancel(with: .normalClosure, reason: nil) }
                continuation.finish()
            }
            continuation.onTermination = { _ in
                receiving.cancel()
                sending.cancel()
            }
        }
    }

    func send(_ message: ClientMessage) {
        outgoingContinuation.yield(.string(message.json))
    }

    func send(audio: Data) {
        outgoingContinuation.yield(.data(audio))
    }

    func close() {
        outgoingContinuation.finish()
    }
}
