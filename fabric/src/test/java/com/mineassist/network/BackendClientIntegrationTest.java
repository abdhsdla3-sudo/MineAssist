package com.mineassist.network;

public final class BackendClientIntegrationTest {
	private BackendClientIntegrationTest() {
	}

	public static void main(String[] args) throws Exception {
		BackendClient client = new BackendClient(BackendClient.DEFAULT_BASE_URL);
		var health = client.health().get();
		if (!"ok".equals(health.status()) || health.apiVersion() != 1) {
			throw new AssertionError("Unexpected Backend health response: " + health);
		}

		var echo = client.echo("{\"mode\":\"test\",\"question\":\"한글 연결 확인\"}").get();
		if (!"ok".equals(echo.status())) {
			throw new AssertionError("Unexpected Backend echo response: " + echo);
		}
	}
}
