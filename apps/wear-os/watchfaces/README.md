# Let Bubble Arcs 1.6

![Let Bubble Arcs](bubble/src/main/res/drawable/preview.png)

[Скачать собранный APK 1.5](dist/Let-Bubble-Arcs-1.5.apk) · Wear OS 4+.
Крупные надутые цифры **Pixel Inflate** (`let_inflate.ttf`) занимают центр циферблата,
а вокруг них расположены **6 прямых настраиваемых виджетов** в фигурах Material 3 Expressive:
две широкие капсулы сверху и снизу (с живым прогресс-баром для `RANGED_VALUE`) и четыре
боковых бейджа (мягкие сквирклы + 6- и 8-лепестковые фестоны с круговой шкалой прогресса).
Прямо в редакторе на часах доступны **6 цветовых палитр**: Monochrome, Indigo, Plum,
Sage, Copper и Ice. В AOD остаются приглушённое время и тонкие 2 px контуры всех шести полей.

**Установка:** [Wear Installer 2](../../../README.md#on-your-phone-and-watch).
Выбери **Let Bubble Arcs**, выбери цветовую палитру и настрой 6 виджетов.
Пакет `dev.homelet.watchface.arcs` (обновляется поверх 1.3–1.5 без смены пакета и подписи).
Превью — макет с примерными данными, не снимок с часов.

### Что изменилось в 1.6

- **Крупные надутые цифры Pixel Inflate:** добавлен собственный компактный векторный
  TrueType-шрифт `let_inflate.ttf` (~2.8 КБ), повторяющий геометрию настольного Bubble Clock,
  с плотным наложением и чёрным разделительным ореолом (`width="7"`).
- **6 прямых настраиваемых виджетов вокруг часов:** вместо повёрнутых дуговых надписей
  вокруг циферблата размещены 2 горизонтальные капсулы (сверху/снизу) и 4 боковых
  виджета (2 сквиркла + 2 фестона) с поддержкой `SHORT_TEXT`, `RANGED_VALUE` (линия или
  круговое кольцо прогресса), `MONOCHROMATIC_IMAGE` и `EMPTY`.
- **Выбор цветовой темы на часах:** добавлена конфигурация `<ColorConfiguration id="themeColor">`
  (Monochrome, Indigo, Plum, Sage, Copper, Ice), автоматически тонирующая цифры, карточки,
  иконки и индикаторы прогресса.

### Сборка Bubble Arcs

Единственная версия — Bubble Arcs. Исходники в `bubble/`. Для выпуска подписанного
обновления `dist/Let-Bubble-Arcs-1.6.apk` нужен исходный ключ `signing/arcs/`,
который не входит в Git. Сборка использует JDK и Android SDK 35 через
`apps/android/letwidgets/build.py`.

```sh
python3 apps/wear-os/watchfaces/tools/inflate_font.py
python3 apps/wear-os/watchfaces/tools/bubble_shapes.py
python3 apps/wear-os/watchfaces/tools/check_bubble_layout.py
python3 apps/wear-os/watchfaces/tools/bubble_preview.py
python3 apps/wear-os/watchfaces/tools/bubble_preview.py --theme indigo --output /tmp/bubble-indigo.png
python3 apps/wear-os/watchfaces/tools/bubble_preview.py --ambient --output /tmp/bubble-ambient.png
python3 apps/wear-os/watchfaces/build.py --offline --validator /path/to/wff-validator.jar
```

Проверка геометрии и превью требуют Pillow (генерация `let_inflate.ttf` также использует
Cairo, NumPy и fonttools). Проверка перебирает 1440 минут в обоих форматах времени
(2880 комбинаций), вычисляет выражения из XML, проверяет все 6 цветовых палитр,
границы круглого экрана, отсутствие обрезки контуров и шесть непересекающихся областей
нажатия. Официальный WFF validator проверяет XML; сборка проверяет подпись, zipalign
и отсутствие DEX.

Исходный числовой шрифт **Let Bubble** (`homelet_bubble.ttf`, SIL OFL) и лицензия
[FONT-LICENSE.md](FONT-LICENSE.md) сохранены для совместимости.

## Установка на часы

ПК и часы подключи к одной Wi-Fi сети. На часах включи режим разработчика
(несколько нажатий по номеру сборки в сведениях о ПО), затем ADB debugging и
Wireless debugging. В беспроводной отладке выбери сопряжение по коду.

На Arch для команды adb нужен пакет `android-tools`. Выполни из корня репозитория:

```sh
adb pair WATCH_IP:PAIRING_PORT
# Введи код с часов. Порт подключения отличается от порта сопряжения:
adb connect WATCH_IP:DEBUG_PORT
adb -s WATCH_IP:DEBUG_PORT install -r apps/wear-os/watchfaces/dist/Let-Bubble-Arcs-1.6.apk
```

IP и оба порта бери с экрана часов. После установки удерживай текущий циферблат,
открой добавление циферблата и выбери **Let Bubble Arcs**. Затем **Изменить** →
выбери палитру и одно из шести полей. После установки беспроводную отладку можно выключить.

Каждое поле поддерживает короткий текст, значение диапазона и монохромную иконку.
Можно назначить доступные на часах источники: погоду, батарею, шаги, пульс,
дату или ярлык приложения. Список зависит от установленных приложений и их
поддержки этих типов complications. Можно выбрать «Пусто».
Начальные источники: дата сверху, шаги и день недели слева, пульс и восход/закат справа,
батарея с прогресс-баром снизу. Нажатия обрабатывает Wear OS через действие выбранного источника.

Документация: [Watch Face Format](https://developer.android.com/training/wearables/wff/setup),
[complications](https://developer.android.com/training/wearables/wff/complications),
[Wi-Fi debugging](https://developer.android.com/training/wearables/get-started/debugging),
[официальный валидатор](https://github.com/google/watchface/releases).
