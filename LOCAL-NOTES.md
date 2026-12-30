# Gesture Control — локальная установка (2026-12-31)

## Где что лежит

- Проект: `/home/hiteen/Projects/gesture-control` (ext4)
- Виртуальное окружение: `.venv` (Python 3.12.3, `/usr/bin/python3.12`)
- Модель: `hand_landmarker.task` (7.5 MB), веб-библиотеки в `web/static/lib/`
- Конфиг: `~/.gesture_control/config.yaml`, лог: `~/.gesture_control/gesture.log`

## Запуск

| Команда | Что делает |
|---|---|
| `./start-dashboard.sh` | веб-дашборд на http://127.0.0.1:5000 (порт: `PORT=...`) |
| `./start-cv.sh` | режим окна OpenCV (HUD, калибровка клавишами) |
| `./stop.sh` | остановить запущенный экземпляр |

В меню приложений KDE добавлены пункты: «Gesture Control — Dashboard»,
«Gesture Control — OpenCV», «Gesture Control — Stop»
(`~/.local/share/applications/gesture-control-*.desktop`).

## Изменённые настройки в `~/.gesture_control/config.yaml`

| Параметр | Было | Стало | Почему |
|---|---|---|---|
| `display.width/height` | 1366×768 | 3840×1080 | два монитора 1920×1080 рядом (DP-2 + DP-1-1) |
| `camera.auto_exposure` | false | true | ручное значение `exposure: -6` камера не принимала (читалось -1), авто-экспозиция работает |
| `camera.auto_white_balance` | false | true | то же самое для баланса белого |
| `preprocessing.enable_bg_subtraction` | true | **false** | MOG2-маска стирает неподвижную руку за 1–4 кадра (проверено на фото: детекция падает после 1-го кадра); с `false` рука детектится стабильно |
| `gestures.swipe_drag_enabled` | false | true | свайп вверх/вниз = Alt+drag окна (как обещает README; KDE двигает окно по Alt+ЛКМ) |

## Локальные патчи (поверх upstream `f970fff`)

- `tracker.py` — `process()`: `self._detection_quality` сбрасывается в 0, если рука
  пропала (раньше в дашборде висело старое значение «Quality»).
- `config.py` — свойство `CAMERA_INDEX` возвращало `self.camera.index`
  (такого поля нет → AttributeError); теперь `self.camera.device`.
- `gestures.py` — **`_classify_pose`: ветка POINTING стояла после `if num_extended <= 1: FIST`**
  и была недостижима. Палец с вытянутым указательным классифицировался как FIST →
  ESCAPE на каждом кадре → приложение слало Esc в активное окно (Hermes Desktop
  трактовал это как «прервать ход»). Теперь POINTING проверяется раньше FIST.
- `gestures.py` — состояние POINT (курсор) блокировало все pinch-жесты: переходы
  left/right/middle click и peace требовали `current.type == NONE`. Теперь
  `idle = (NONE, POINT)`.
- `gestures.py` — FIST → ESCAPE теперь требует удержания кулака `fist_escape_hold_sec`
  (0.5 с) и отсутствия активного щипка (щипок поджимает указательный палец и раньше
  выглядел как кулак). Один ESC на жест.
- `gestures.py` — двойной клик: код ставил DOUBLE_CLICK и тут же перезаписывал его
  на LEFT_CLICK; переписан. `controller.py`: DOUBLE_CLICK и ESCAPE срабатывают
  один раз на жест, а не каждый кадр.
- `gestures.py` — **open-hand свайпы не были реализованы** (`_velocity_buffer`
  никто не читал, SWIPE_UP/DOWN нигде не выставлялись). Добавлено: при позе OPEN
  и смещении указательного пальца ≥ `swipe_distance_threshold` (0.15) за окно
  из 5 кадров → SWIPE_LEFT/RIGHT/UP/DOWN.
- `config.py` — новые поля: `gestures.fist_escape_hold_sec` (0.5),
  `gestures.swipe_distance_threshold` (0.15).
- `config.py` / `controller.py` / `dashboard.html` — новый переключатель
  `gestures.pointer_control_enabled` (дефолт true): при `false` указательный
  палец НЕ двигает курсор, жесты (клики, скролл, свайпы, скриншот, Esc)
  срабатывают в текущей позиции курсора. В дашборде: вкладка Gestures →
  Toggles → «Pointer Control (finger → mouse)». Сейчас в конфиге `false`.
  Ограничения при выключенном указателе: drag не тянет курсор (он не движется),
  экранная клавиатура (keyboard mode) не работает — ей нужен hover по курсору.
- `swipe_drag_enabled` выключен: путь DRAG_WINDOW в `controller.py` передаёт
  нормализованные координаты (0..1) в `mouse.position` → курсор улетает в угол;
  свайп вверх/вниз при этом делает scroll.

## Калибровка порогов под руку

`./record-pinch.sh` — записывает реальные pinch-расстояния с камеры по фазам
(point / left / right / middle / mode_switch / open_hand / fist) в
`~/.gesture_control/pinch_record_*.csv` и печатает сводку min/p10/p50/p90.

## Что проверено

- `pytest tests/` — 7 passed.
- Камера: `/dev/video0` (USB2.0 HD UVC WebCam), 640×480, OpenCV 5.1, MediaPipe 1.5.0.
- Детекция руки: на тестовом фото MediaPipe (woman_hands.jpg) `hand_detected=True`,
  quality 0.55–0.91; после отключения bg_subtraction держится все 10 кадров.
- Дашборд: `GET /` → 200, `/api/state`, `/api/cameras` отвечают; SocketIO шлёт
  `state_snapshot`, `video_frame` (~15 КБ JPEG), `metrics_update`.
- Режим OpenCV: стартует, `VisionTracker` инициализируется, чисто выходит по Ctrl+C.

## Особенности

- `/dev/video1` — metadata-устройство той же камеры (не открывается). В списке
  камер дашборда оно тоже появляется — выбирать надо `/dev/video0`.
- В тёмной комнате камера отдаёт 7–15 fps (длинная выдержка) — это не тормоза кода:
  препроцессинг 4 мс + MediaPipe 9 мс на кадр.
- `run_dashboard.py` по умолчанию слушает `0.0.0.0`; скрипты запускают на `127.0.0.1`.
- Калибровка: в окне OpenCV клавиша `c` — ROI по 4 углам, `C` — калибровка экрана,
  `x` — сброс. В дашборде всё то же через вкладки настроек.
