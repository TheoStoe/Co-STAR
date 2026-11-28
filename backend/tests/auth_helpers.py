import base64

TEST_PASSWORD = 'test-only-pässword'
AUTH_HEADERS = {'Authorization': 'Basic ' + base64.b64encode(('tester:' + TEST_PASSWORD).encode()).decode()}
