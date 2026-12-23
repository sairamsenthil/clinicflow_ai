from fastapi.testclient import TestClient

from app.main import app


def main():
    with TestClient(app) as client:
        response = client.get("/health")

        print("Health status:", response.status_code)
        print("Health response:", response.json())

        print(
            "Graph initialized:",
            hasattr(app.state, "receptionist_graph"),
        )

        # Read registered API paths from OpenAPI.
        openapi_response = client.get("/openapi.json")
        paths = openapi_response.json().get("paths", {})

        workflow_routes = [
            path
            for path in paths
            if "workflows" in path
        ]

        print("Workflow routes:", workflow_routes)


if __name__ == "__main__":
    main()