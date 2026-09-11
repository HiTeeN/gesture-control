# Contributing to Gesture Control

Thank you for your interest in contributing! This document provides guidelines
for contributing to the project.

## Getting Started

1. Clone the repository:
   ```bash
   git clone https://github.com/PioBisleri/gesture-control.git
   cd gesture-control
   ```

2. Create a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   pip install -r requirements_web.txt
   ```

3. Copy the example config and customize:
   ```bash
   cp config.yaml ~/.gesture_control/config.yaml
   ```

## Development Setup

```bash
# Run OpenCV-only mode
python main.py

# Run web dashboard mode
python run_dashboard.py
```

## Code Style

- Line length: 100 characters
- Use type hints on all public functions
- Follow the existing naming conventions
- Run `ruff check` and `ruff format` before committing

## Adding New Gestures

1. Add `GestureType` enum value in `gestures.py`
2. Add threshold fields in `config.py` `GesturesConfig`
3. Add UI sliders in `dashboard.html`
4. Add action handler in `controller.py`
5. Update `overlay.py` colors and icons
6. Update `config.yaml` with default values

## Running Tests

```bash
pip install pytest
pytest tests/ -v
```

## Submitting a Pull Request

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
