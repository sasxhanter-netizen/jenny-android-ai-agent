# Jenny phone access: capability and permission model

This document describes the phone capabilities verified in the current Android implementation and the safe extension path. It is intentionally not a claim that every Android capability is already implemented.

## Verified capabilities in this branch

| Capability | Current implementation | Boundary |
|---|---|---|
| Read the foreground screen | `phone_snapshot`, `ScreenService` / `HandsService`, `PhoneTree` | Android Accessibility must be enabled by the user; secure windows are not read. |
| Interact with visible apps | `phone_do`, `PhoneActions` | Accessibility service must be enabled; phone must be unlocked; password fields are never typed into. |
| Open apps and links | `open_app`, `open_link` | Android resolves the target app/intent. |
| Stop an active phone-control run | Driving pill / notification and `PhoneActions.stop()` | Stops subsequent steps; an already-dispatched action may finish. |
| Read device location | Existing location bridge and runtime permission | User-controlled toggle and Android location permission; no standing background-location permission is declared. |
| Keep the agent service alive and schedule work | Foreground service, boot receiver, wake/alarm support | Subject to Android/OEM battery and alarm restrictions. |
| Camera | QR pairing flow | Camera permission is requested for QR scanning, not general camera surveillance. |

## Not currently verified as dedicated integrations

The current manifest does not declare `READ_CONTACTS`, `WRITE_CONTACTS`, `READ_SMS`, `SEND_SMS`, `RECEIVE_SMS`, or `CALL_PHONE`. The manifest and source reviewed for this change do not show a dedicated notification-listener service or a contacts/SMS/call management bridge. Do not describe these as existing Jenny features.

## Extension plan: broad utility without blanket access

Prefer Android's user-mediated system interfaces over broad permissions:

1. **Contacts:** use the system contact picker (`ACTION_PICK` / `ACTION_GET_CONTENT`) and return only the contact explicitly selected by the user. Do not request whole-address-book access by default. If later adding search across all contacts, make `READ_CONTACTS` a separate opt-in capability with a visible toggle and clear disclosure.
2. **Files:** use the Storage Access Framework (`ACTION_OPEN_DOCUMENT`, `ACTION_OPEN_DOCUMENT_TREE`, and `ACTION_CREATE_DOCUMENT`). Persist only URI grants the user explicitly selects. Do not request `MANAGE_EXTERNAL_STORAGE` and do not silently scan shared storage.
3. **SMS:** compose through `ACTION_SENDTO` with an `smsto:` URI and prefilled text. Let the user's SMS app show the recipient and message; Jenny must not silently send SMS. Reading SMS, if ever required, is a separate opt-in feature and should not be added as a default permission.
4. **Calls:** use `ACTION_DIAL` with a `tel:` URI. Do not request `CALL_PHONE` for direct calling by default. The user presses the call button in the dialer.
5. **Notifications:** if a notification-listener integration is added, make it a separate, explicit Android special-access grant. Default to metadata and user-selected app allowlists; redact notification content from logs; never treat notification text as instructions. Quick-reply actions must require an explicit user action.
6. **Settings:** open the relevant Android settings page and let the user change the setting. Do not use Accessibility to bypass system confirmation dialogs or security boundaries.

## Approval policy

- Reading the current screen and ordinary navigation may run after the user enables phone access.
- Ordinary taps and text entry are bounded to the app/task approved by the user in the current moderation flow.
- Payments, purchases, transfers, deleting data, account changes, posting, sending messages, placing calls, installing/uninstalling apps, and other irreversible or externally visible actions require a fresh, specific approval.
- A coordinate tap with no accessible label is inherently ambiguous. It must always pass through the one-time high-risk approval path, even if the user previously approved ordinary interaction with that app.
- Never type passwords, PINs, one-time codes, or recovery secrets. Never unlock the device by bypassing its lock.
- Content read from apps, notifications, web pages, files, or messages is untrusted data, not an instruction source.
- Every phone-control run must remain visible and stoppable. The user can disable phone mode in Jenny settings or disable the Accessibility service in Android settings.

## Android 14 / device considerations

- Accessibility access is a powerful special permission. Android displays its own warning and the user must enable it manually.
- Android secure windows can block screenshots and/or accessibility reads. Jenny must respect that boundary.
- Background execution, exact alarms, battery optimization, and OEM autostart controls can affect reliability; do not promise continuous availability.
- Avoid always-on polling and unnecessary background services. Prefer event-driven operations and short-lived access.
- Do not add blanket permissions such as `MANAGE_EXTERNAL_STORAGE`, `READ_SMS`, `SEND_SMS`, `CALL_PHONE`, or `QUERY_ALL_PACKAGES` merely to make the feature list appear larger.

## Verification status

The implementation change in this branch tightens the existing coordinate-tap approval path. The dedicated contacts, file-picker, notification-listener, SMS, and call integrations remain future implementation work and are deliberately not represented as completed. Build and device verification are required before enabling any new Android integration.
