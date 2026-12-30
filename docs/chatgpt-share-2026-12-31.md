О, тут за последние годы довольно интересное направление сформировалось. Причём я бы разделил его на три уровня:

1. **Hand tracking** — распознавание положения кисти, пальцев и отдельных жестов через обычную RGB-камеру.
2. **Gesture-based HCI** — полноценное управление интерфейсом: курсор, клики, скроллинг, перетаскивание, комбинации жестов.
3. **Vision-based computer control** — более сложная система, которая распознаёт не только положение рук, но и контекст действий, позу тела, намерение пользователя.

Если говорить о практическом управлении обычным Linux/Windows-компьютером через веб-камеру, я бы в первую очередь смотрел на OpenCV/MediaPipe и проекты поверх них. Если хочется чего-то действительно нового — на сочетание hand tracking с VLM и агентным управлением.



---

О, тут за последние годы довольно интересное направление сформировалось. Причём я бы разделил его на три уровня:

1. **Hand tracking** — распознавание положения кисти, пальцев и отдельных жестов через обычную RGB-камеру.
2. **Gesture-based HCI** — полноценное управление интерфейсом: курсор, клики, скроллинг, перетаскивание, комбинации жестов.
3. **Vision-based computer control** — более сложная система, которая распознаёт не только положение рук, но и контекст действий, позу тела, намерение пользователя.

Если говорить о практическом управлении обычным Linux/Windows-компьютером через веб-камеру, я бы в первую очередь смотрел на OpenCV/MediaPipe и проекты поверх них. Если хочется чего-то действительно нового — на сочетание hand tracking с VLM и агентным управлением.

## 1. Готовые проекты, которые стоит попробовать

Я нашёл несколько интересных вариантов, в том числе проекты с довольно свежей реализацией.

<box gap={3}>
  <row align=start gap={3}>
    <AsyncImage query="NonMouse webcam hand gesture mouse control application interface" aspectRatio="5:4" maxWidth="112px"/>
    <box flex="1" gap={1}>
      **1. <Link ref="turn833447search8" title="NonMouse"/>**
      <badge color="success">Готовое приложение</badge>
      - Windows, macOS, Linux.
      - Управление курсором через веб-камеру.
      - Распознавание рук и жестов.
      - Версия 2.7.0.
      - Для Linux есть установка через Python/PyPI.

      Хороший кандидат, если хочется просто установить и попробовать.
    </box>
  </row>
  <divider color="subtle"/>
  <row align=start gap={3}>
    <AsyncImage query="PioBisleri gesture control Linux webcam real time dashboard hand skeleton" aspectRatio="5:4" maxWidth="112px"/>
    <box flex="1" gap={1}>
      **2. <Link ref="turn833447search6" title="Gesture Control by PioBisleri"/>**
      <badge color="success">Linux</badge>
      - MediaPipe + OpenCV + pynput.
      - Более 15 жестов.
      - Управление мышью, клавиатурой и окнами.
      - Веб-панель с FPS, задержкой и качеством распознавания.
      - Можно использовать смартфон через DroidCam.

      Особенно интересен наличием диагностической панели. Но заявлена поддержка X11, а не полноценная поддержка Wayland.
    </box>
  </row>
  <divider color="subtle"/>
  <row align=start gap={3}>
    <AsyncImage query="MantumTech gesture control hand webcam cursor gestures demonstration" aspectRatio="5:4" maxWidth="112px"/>
    <box flex="1" gap={1}>
      **3. <Link ref="turn833447search2" title="MantumTech Gesture Control"/>**
      - Windows, Linux, macOS.
      - Два режима: управление ладонью и кончиками пальцев.
      - Клики, перетаскивание, скроллинг, зум.
      - Калибровка и JSON-конфигурация.

      Привлекает тем, что предлагает разные способы управления, а не один набор жестов.
    </box>
  </row>
  <divider color="subtle"/>
  <row align=start gap={3}>
    <AsyncImage query="AirTouch AirInk hand tracking webcam air drawing demonstration" aspectRatio="5:4" maxWidth="112px"/>
    <box flex="1" gap={1}>
      **4. <Link ref="turn833447search3" title="AirTouch / AirInk"/>**
      <badge color="info">Интересная архитектура</badge>
      - MediaPipe для трекинга.
      - Adaptive Kalman для стабилизации движения.
      - Отдельная машина состояний для жестов.
      - Управление компьютером и рисование в воздухе.

      Особенно интересен подход к устранению дрожания и ложных срабатываний. Но проект ориентирован на Windows.
    </box>
  </row>
  <divider color="subtle"/>
  <row align=start gap={3}>
    <AsyncImage query="Mausely AI hand gesture mouse dashboard application" aspectRatio="5:4" maxWidth="112px"/>
    <box flex="1" gap={1}>
      **5. <Link ref="turn833447search10" title="Mausely"/>**
      <badge color="success">Нетребовательный к железу</badge>
      - C++ и ONNX Runtime.
      - Локальная работа без облака.
      - Заявленные примерно 8 мс обработки кадра даже на старом CPU.
      - Можно записывать собственные жесты и дообучать классификатор.

      Интересен возможностью персонального обучения. Но сейчас ориентирован на Windows.
    </box>
  </row>
</box>

## 2. Технологическая основа: MediaPipe и не только

Здесь самое интересное не конкретные приложения, а то, что лежит под ними.

<AsyncImageGroup query={["Google MediaPipe hand landmark 21 keypoints visualization","MediaPipe gesture recognizer hand tracking 3D landmarks demo","computer vision two hand tracking gesture recognition visualization"]} aspectRatio="5:4" layout="bento-four"/>

**<Entity value="MediaPipe" category="software" disambig="Google framework for on-device machine learning and computer vision"/> Hand Landmarker / Gesture Recognizer** — на мой взгляд, наиболее разумная отправная точка для самостоятельной системы.

Он умеет:
- Обнаруживать две руки.
- Отслеживать 21 ключевую точку каждой руки.
- Возвращать координаты в 3D-пространстве.
- Определять левую и правую руку.
- Распознавать базовые жесты.
- Использовать собственный классификатор жестов.

Причём можно не ограничиваться стандартными жестами вроде Victory или Open Palm: собственный классификатор позволяет расширять словарь. <Cite refs={["turn833447search0","turn833447search1"]}/>

Документация: <Link url="https://developers.google.com/edge/mediapipe/solutions/vision/gesture_recognizer" title="MediaPipe Gesture Recognizer"/>.

## 3. Что я считаю следующим поколением жестового управления

Большинство перечисленных проектов работают по довольно простой схеме:

<box border radius="lg" padding={3} gap={2} align=center>
  <box background="rgba(59,130,246,0.10)" radius="md" padding={3} width="100%" align=center>
    **Камера**
    <caption>Видеопоток 30–60 FPS</caption>
  </box>
  <icon name="arrow-down" color="secondary" size="lg"/>
  <box background="rgba(59,130,246,0.10)" radius="md" padding={3} width="100%" align=center>
    **Hand tracking**
    <caption>Положение кисти и суставов</caption>
  </box>
  <icon name="arrow-down" color="secondary" size="lg"/>
  <box background="rgba(59,130,246,0.10)" radius="md" padding={3} width="100%" align=center>
    **Gesture recognition**
    <caption>Классификация жеста и движения</caption>
  </box>
  <icon name="arrow-down" color="secondary" size="lg"/>
  <box background="rgba(59,130,246,0.10)" radius="md" padding={3} width="100%" align=center>
    **Action mapping**
    <caption>Click, drag, scroll, shortcuts</caption>
  </box>
  <icon name="arrow-down" color="secondary" size="lg"/>
  <box background="rgba(34,197,94,0.10)" radius="md" padding={3} width="100%" align=center>
    **Операционная система**
  </box>
</box>

Но мне кажется, гораздо интереснее сделать систему с несколькими уровнями распознавания:

| Уровень | Что распознаёт |
|---|---|
| Геометрический | Положение пальцев, расстояния, углы |
| Динамический | Траектории, скорость, ускорение |
| Контекстный | Что сейчас происходит на экране |
| Семантический | Какое действие человек намеревается выполнить |

Например, система могла бы отличать:
- Случайное движение руки от намеренного жеста.
- Указание на объект от попытки переместить курсор.
- Жест масштабирования от обычного движения двух рук.
- Команду переключения окна от случайного взмаха.

Для этого можно объединить MediaPipe, временную модель распознавания последовательностей (например, LSTM/TCN/Transformer) и небольшой decision-модуль. VLM здесь можно подключать эпизодически, для контекстной интерпретации, а не на каждый кадр: иначе задержки и вычислительные затраты будут неоправданны.

## 4. Что бы я выбрал для твоего компьютера

С учётом твоего Kubuntu и RTX 3060 6 GB VRAM:

| Вариант | Моя оценка |
|---|---|
| PioBisleri Gesture Control | Первым попробовать на Linux/X11 |
| NonMouse | Проверить как готовое решение |
| MantumTech | Альтернатива для экспериментов |
| MediaPipe + собственный контроллер | Самый перспективный для развития |

Важная оговорка: если у тебя KDE работает через Wayland, системная эмуляция мыши и клавиатуры может потребовать отдельного решения. У PioBisleri прямо заявлен X11.

**Мой фаворит — не готовое приложение, а собственный gesture-input engine на базе MediaPipe.** Он мог бы стать отдельным универсальным слоем ввода, доступным Hermes или другому агенту.

И тут есть интересная перспектива: агент не просто получает события мыши, а получает структурированные события вроде `hand_left.pointing`, `hand_right.pinch`, `two_hands.zoom`, вместе с координатами, уверенностью распознавания и временной последовательностью.

---

Кстати, хочу уточнить одну вещь, потому что она сильно меняет подбор технологий.

**Ты хочешь прежде всего управлять компьютером руками без мыши (Air Mouse), или тебя интересует полноценный бесконтактный интерфейс — жесты в пространстве, комбинации обеих рук, управление окнами, приложениями и командами для AI-агента?** Это уже несколько разные классы систем.

---

If you want, I can:

- Обсудить цель управления жестами
- Помочь подобрать подходящий проект для Kubuntu
- Пояснить, как создать кастомный движок на базе MediaPipe

---

## 1. Готовые проекты, которые стоит попробовать

Я нашёл несколько интересных вариантов, в том числе проекты с довольно свежей реализацией.

<box gap={3}>
  <row align=start gap={3}>
    <AsyncImage query="NonMouse webcam hand gesture mouse control application interface" aspectRatio="5:4" maxWidth="112px"/>
    <box flex="1" gap={1}>
      **1. <Link ref="turn833447search8" title="NonMouse"/>**
      <badge color="success">Готовое приложение</badge>
      - Windows, macOS, Linux.
      - Управление курсором через веб-камеру.
      - Распознавание рук и жестов.
      - Версия 2.7.0.
      - Для Linux есть установка через Python/PyPI.

      Хороший кандидат, если хочется просто установить и попробовать.
    </box>
  </row>
  <divider color="subtle"/>
  <row align=start gap={3}>
    <AsyncImage query="PioBisleri gesture control Linux webcam real time dashboard hand skeleton" aspectRatio="5:4" maxWidth="112px"/>
    <box flex="1" gap={1}>
      **2. <Link ref="turn833447search6" title="Gesture Control by PioBisleri"/>**
      <badge color="success">Linux</badge>
      - MediaPipe + OpenCV + pynput.
      - Более 15 жестов.
      - Управление мышью, клавиатурой и окнами.
      - Веб-панель с FPS, задержкой и качеством распознавания.
      - Можно использовать смартфон через DroidCam.

      Особенно интересен наличием диагностической панели. Но заявлена поддержка X11, а не полноценная поддержка Wayland.
    </box>
  </row>
  <divider color="subtle"/>
  <row align=start gap={3}>
    <AsyncImage query="MantumTech gesture control hand webcam cursor gestures demonstration" aspectRatio="5:4" maxWidth="112px"/>
    <box flex="1" gap={1}>
      **3. <Link ref="turn833447search2" title="MantumTech Gesture Control"/>**
      - Windows, Linux, macOS.
      - Два режима: управление ладонью и кончиками пальцев.
      - Клики, перетаскивание, скроллинг, зум.
      - Калибровка и JSON-конфигурация.

      Привлекает тем, что предлагает разные способы управления, а не один набор жестов.
    </box>
  </row>
  <divider color="subtle"/>
  <row align=start gap={3}>
    <AsyncImage query="AirTouch AirInk hand tracking webcam air drawing demonstration" aspectRatio="5:4" maxWidth="112px"/>
    <box flex="1" gap={1}>
      **4. <Link ref="turn833447search3" title="AirTouch / AirInk"/>**
      <badge color="info">Интересная архитектура</badge>
      - MediaPipe для трекинга.
      - Adaptive Kalman для стабилизации движения.
      - Отдельная машина состояний для жестов.
      - Управление компьютером и рисование в воздухе.

      Особенно интересен подход к устранению дрожания и ложных срабатываний. Но проект ориентирован на Windows.
    </box>
  </row>
  <divider color="subtle"/>
  <row align=start gap={3}>
    <AsyncImage query="Mausely AI hand gesture mouse dashboard application" aspectRatio="5:4" maxWidth="112px"/>
    <box flex="1" gap={1}>
      **5. <Link ref="turn833447search10" title="Mausely"/>**
      <badge color="success">Нетребовательный к железу</badge>
      - C++ и ONNX Runtime.
      - Локальная работа без облака.
      - Заявленные примерно 8 мс обработки кадра даже на старом CPU.
      - Можно записывать собственные жесты и дообучать классификатор.

      Интересен возможностью персонального обучения. Но сейчас ориентирован на Windows.
    </box>
  </row>
</box>

## 2. Технологическая основа: MediaPipe и не только

Здесь самое интересное не конкретные приложения, а то, что лежит под ними.

<AsyncImageGroup query={["Google MediaPipe hand landmark 21 keypoints visualization","MediaPipe gesture recognizer hand tracking 3D landmarks demo","computer vision two hand tracking gesture recognition visualization"]} aspectRatio="5:4" layout="bento-four"/>

**<Entity value="MediaPipe" category="software" disambig="Google framework for on-device machine learning and computer vision"/> Hand Landmarker / Gesture Recognizer** — на мой взгляд, наиболее разумная отправная точка для самостоятельной системы.

Он умеет:
- Обнаруживать две руки.
- Отслеживать 21 ключевую точку каждой руки.
- Возвращать координаты в 3D-пространстве.
- Определять левую и правую руку.
- Распознавать базовые жесты.
- Использовать собственный классификатор жестов.

Причём можно не ограничиваться стандартными жестами вроде Victory или Open Palm: собственный классификатор позволяет расширять словарь. <Cite refs={["turn833447search0","turn833447search1"]}/>

Документация: <Link url="https://developers.google.com/edge/mediapipe/solutions/vision/gesture_recognizer" title="MediaPipe Gesture Recognizer"/>.



---

## 3. Что я считаю следующим поколением жестового управления

Большинство перечисленных проектов работают по довольно простой схеме:

<box border radius="lg" padding={3} gap={2} align=center>
  <box background="rgba(59,130,246,0.10)" radius="md" padding={3} width="100%" align=center>
    **Камера**
    <caption>Видеопоток 30–60 FPS</caption>
  </box>
  <icon name="arrow-down" color="secondary" size="lg"/>
  <box background="rgba(59,130,246,0.10)" radius="md" padding={3} width="100%" align=center>
    **Hand tracking**
    <caption>Положение кисти и суставов</caption>
  </box>
  <icon name="arrow-down" color="secondary" size="lg"/>
  <box background="rgba(59,130,246,0.10)" radius="md" padding={3} width="100%" align=center>
    **Gesture recognition**
    <caption>Классификация жеста и движения</caption>
  </box>
  <icon name="arrow-down" color="secondary" size="lg"/>
  <box background="rgba(59,130,246,0.10)" radius="md" padding={3} width="100%" align=center>
    **Action mapping**
    <caption>Click, drag, scroll, shortcuts</caption>
  </box>
  <icon name="arrow-down" color="secondary" size="lg"/>
  <box background="rgba(34,197,94,0.10)" radius="md" padding={3} width="100%" align=center>
    **Операционная система**
  </box>
</box>

Но мне кажется, гораздо интереснее сделать систему с несколькими уровнями распознавания:

| Уровень | Что распознаёт |
|---|---|
| Геометрический | Положение пальцев, расстояния, углы |
| Динамический | Траектории, скорость, ускорение |
| Контекстный | Что сейчас происходит на экране |
| Семантический | Какое действие человек намеревается выполнить |

Например, система могла бы отличать:
- Случайное движение руки от намеренного жеста.
- Указание на объект от попытки переместить курсор.
- Жест масштабирования от обычного движения двух рук.
- Команду переключения окна от случайного взмаха.

Для этого можно объединить MediaPipe, временную модель распознавания последовательностей (например, LSTM/TCN/Transformer) и небольшой decision-модуль. VLM здесь можно подключать эпизодически, для контекстной интерпретации, а не на каждый кадр: иначе задержки и вычислительные затраты будут неоправданны.

## 4. Что бы я выбрал для твоего компьютера

С учётом твоего Kubuntu и RTX 3060 6 GB VRAM:

| Вариант | Моя оценка |
|---|---|
| PioBisleri Gesture Control | Первым попробовать на Linux/X11 |
| NonMouse | Проверить как готовое решение |
| MantumTech | Альтернатива для экспериментов |
| MediaPipe + собственный контроллер | Самый перспективный для развития |

Важная оговорка: если у тебя KDE работает через Wayland, системная эмуляция мыши и клавиатуры может потребовать отдельного решения. У PioBisleri прямо заявлен X11.

**Мой фаворит — не готовое приложение, а собственный gesture-input engine на базе MediaPipe.** Он мог бы стать отдельным универсальным слоем ввода, доступным Hermes или другому агенту.

И тут есть интересная перспектива: агент не просто получает события мыши, а получает структурированные события вроде `hand_left.pointing`, `hand_right.pinch`, `two_hands.zoom`, вместе с координатами, уверенностью распознавания и временной последовательностью.

---

Кстати, хочу уточнить одну вещь, потому что она сильно меняет подбор технологий.

**Ты хочешь прежде всего управлять компьютером руками без мыши (Air Mouse), или тебя интересует полноценный бесконтактный интерфейс — жесты в пространстве, комбинации обеих рук, управление окнами, приложениями и командами для AI-агента?** Это уже несколько разные классы систем.