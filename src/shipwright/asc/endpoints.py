"""App Store Connect endpoint map.

Apple changes paths occasionally. Every URL the project touches lives here so a
breaking change is a one-file patch instead of a scavenger hunt. Verify against
https://developer.apple.com/documentation/appstoreconnectapi before a release.
"""

BASE_URL = "https://api.appstoreconnect.apple.com"

APPS = "/v1/apps"
APP_VERSIONS = "/v1/apps/{app_id}/appStoreVersions"
APP_BUILDS = "/v1/apps/{app_id}/builds"
VERSION = "/v1/appStoreVersions/{version_id}"
VERSION_LOCALIZATIONS = "/v1/appStoreVersions/{version_id}/appStoreVersionLocalizations"
LOCALIZATION = "/v1/appStoreVersionLocalizations/{localization_id}"
REVIEW_SUBMISSIONS = "/v1/reviewSubmissions"
REVIEW_SUBMISSION = "/v1/reviewSubmissions/{submission_id}"
REVIEW_SUBMISSION_ITEMS = "/v1/reviewSubmissionItems"

# User-facing, not API: where a rejection conversation actually happens.
RESOLUTION_CENTER = "https://appstoreconnect.apple.com/apps/{app_id}/appstore/reviewsubmissions"