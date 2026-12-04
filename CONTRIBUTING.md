# Contributing to AirLink

Thank you for your interest in improving AirLink.

## Development Workflow
1. Fork the repository and create a descriptive branch.
2. Ensure all changes adhere to clean code principles and include relevant unit tests.
3. Test your changes locally on Linux with NetworkManager.
4. Verify all tests pass with `pytest -q`.
5. Submit a pull request detailing your improvements.

## Code Standards
- Maintain Python 3.9+ compatibility.
- Ensure all NetworkManager subprocess executions are guarded against invalid inputs.
- Avoid introducing any persistent databases.
