import Foundation
import Security

/// Device-only Keychain storage, separated by backend origin. Never stored in UserDefaults.
enum TesterCredentialStore {
    enum StoreError: Error { case keychain(OSStatus) }

    private static func query(for server: URL) -> [String: Any] {
        [kSecClass as String: kSecClassGenericPassword,
         kSecAttrService as String: "app.costar.tester-access",
         kSecAttrAccount as String: server.absoluteString]
    }

    static func read(for server: URL) throws -> String? {
        var query = query(for: server)
        query[kSecReturnData as String] = true
        query[kSecMatchLimit as String] = kSecMatchLimitOne
        var result: CFTypeRef?
        let status = SecItemCopyMatching(query as CFDictionary, &result)
        if status == errSecItemNotFound { return nil }
        guard status == errSecSuccess, let data = result as? Data,
              let password = String(data: data, encoding: .utf8) else { throw StoreError.keychain(status) }
        return password
    }

    static func save(_ password: String, for server: URL) throws {
        let query = query(for: server)
        let attributes: [String: Any] = [kSecValueData as String: Data(password.utf8),
                                       kSecAttrAccessible as String: kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly]
        var status = SecItemUpdate(query as CFDictionary, attributes as CFDictionary)
        if status == errSecItemNotFound {
            status = SecItemAdd(query.merging(attributes) { _, new in new } as CFDictionary, nil)
        }
        guard status == errSecSuccess else { throw StoreError.keychain(status) }
    }

    static func remove(for server: URL) throws {
        let status = SecItemDelete(query(for: server) as CFDictionary)
        guard status == errSecSuccess || status == errSecItemNotFound else { throw StoreError.keychain(status) }
    }
}
