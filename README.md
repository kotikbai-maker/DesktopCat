# DesktopCat — котик на рабочем столе 🐈

<p align="center">
  <img src="docs/cat.png" width="260" alt="Котик DesktopCat">
</p>

<p align="center">
  <a href="https://github.com/kotikbai-maker/DesktopCat/releases/latest"><img src="https://img.shields.io/github/v/release/kotikbai-maker/DesktopCat?display_name=tag&sort=semver" alt="Последний релиз"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="Лицензия MIT"></a>
  <img src="https://img.shields.io/badge/platform-Windows%2010%7C11-0078D4" alt="Windows 10/11">
</p>

Милый котик, который живёт поверх всех окон на рабочем столе Windows. Его можно гладить,
он мурчит, жмурится и пускает сердечки. А если стукнуть — испугается, мяукнет и отпрыгнет.
Раскраску и звук можно менять в настройках.

<p align="center">
  <img src="docs/preview-colors.png" alt="Все раскраски: спокойный, довольный и испуганный котик">
</p>

## Возможности

- **Глажка** — зажмите левую кнопку мыши на котике и двигайте мышью по нему:
  котик зажмурится, зарумянится, вокруг полетят сердечки, зазвучит мурчание.
- **Испуг и прыжок** — короткий клик по котику: он испугается, мяукнет и отпрыгнет
  в сторону от курсора по дуге, приземлится с облачком пыли.
- **6 раскрасок** — рыжий, серый, чёрный, белый, сиамский, трёхцветный.
- **Звук** — зацикленное мурчание и три варианта «мяу»; звук можно полностью отключить.
- **Живая анимация** — дыхание, моргание, подёргивание ухом, виляние хвостом,
  зрачки следят за курсором.
- **Удобное управление** — правый клик по котику и иконка в системном трее.
- **Автосохранение** — выбранная раскраска, звук и позиция котика запоминаются.
- **Портативность** — один `DesktopCat.exe`, установка и Python не требуются.

## Быстрая установка (готовый `.exe`)

> Требуется Windows 10 или Windows 11 (64-bit). Права администратора не нужны.

1. Откройте страницу релизов:
   **[github.com/kotikbai-maker/DesktopCat/releases/latest](https://github.com/kotikbai-maker/DesktopCat/releases/latest)**
2. Скачайте один из файлов:
   - **`DesktopCat.exe`** — просто запустить, ничего больше не нужно;
   - или **`DesktopCat-v1.0.0-win64.zip`** — архив с `DesktopCat.exe`, `README.md` и `LICENSE`
     (удобно, если хочется держать всё в одной папке).
3. Запустите `DesktopCat.exe` двойным кликом.
4. Котик появится в правом нижнем углу экрана, рядом с часами — иконка в трее.
5. Готово! Настройки и позиция сохранятся автоматически.

### Если Windows показывает SmartScreen

Файл не подписан платным сертификатом, поэтому при первом запуске Windows может показать
синее окно **«Windows защитила ваш компьютер»**:

1. Нажмите **«Подробнее»**.
2. Нажмите **«Выполнить в любом случае»**.

То же самое, если антивирус ругается на PyInstaller-приложение: сборку можно проверить
по контрольной сумме (ниже) или собрать самостоятельно из исходников.

### Проверка контрольной суммы (необязательно)

В релизе лежит файл `SHA256SUMS.txt`. Сравнить хэш скачанного `DesktopCat.exe` можно
в PowerShell:

```powershell
Get-FileHash .\DesktopCat.exe -Algorithm SHA256
Get-Content .\SHA256SUMS.txt
```

Хэши должны совпадать.

### Автозапуск при входе в Windows

Чтобы котик появлялся сразу после включения компьютера:

1. Нажмите `Win + R`, введите `shell:startup` и нажмите Enter.
2. В открывшейся папке нажмите правой кнопкой мыши → **Создать → Ярлык**.
3. Нажмите **Обзор…** и выберите `DesktopCat.exe`.
4. Нажмите **Далее**, задайте имя (например, `Котик`) и нажмите **Готово**.

Ярлык в папке автозагрузки будет запускать котика при каждом входе в систему.

## Управление

| Действие | Что происходит |
|---|---|
| Зажать ЛКМ на котике и двигать мышью | Глажка: котик жмурится, румянится, летят сердечки, звучит мурчание |
| Короткий клик ЛКМ по котику | Котик пугается, мяукает и отпрыгивает в сторону от курсора |
| Правый клик по котику | Контекстное меню: «Настройки…», «Звук», «Вернуть кота на место», «Выход» |
| Клик по иконке котика в трее | Открыть окно настроек |
| Правый клик по иконке в трее | То же меню настроек и выхода |

## Настройки

<p align="center">
  <img src="docs/settings.png" width="520" alt="Окно настроек DesktopCat">
</p>

Окно настроек открывается правым кликом по котику → **«Настройки…»** или кликом
по иконке в трее.

- **Раскраска** — выберите котика в списке слева; предпросмотр и котик на рабочем столе
  обновляются сразу:
  - Рыжий
  - Серый
  - Чёрный
  - Белый
  - Сиамский
  - Трёхцветный
- **Включить звуки** — галочка включает/выключает мурчание и мяуканье. При включении
  котик подтверждает это коротким «мяу».
- **Вернуть кота на место** (в контекстном меню) — возвращает котика в правый нижний угол,
  если он где-то потерялся или ушёл на другой монитор.
- **Выход** — корректно закрывает программу и сохраняет позицию.

Настройки хранятся в файле:

```
%APPDATA%\DesktopCat\config.json
```

Пример содержимого:

```json
{
  "palette": "ginger",
  "sound": true,
  "pos": [1624, 748]
}
```

- `palette` — код раскраски: `ginger`, `grey`, `black`, `white`, `siamese`, `calico`;
- `sound` — `true` / `false`;
- `pos` — координаты окошка котика на экране.

Чтобы сбросить настройки, выйдите из программы и удалите папку `%APPDATA%\DesktopCat`.

## Установка из исходников

Понадобится **Python 3.11 или новее** (при установке отметьте галочку «Add python.exe to PATH»)
и **Git**.

```bat
git clone https://github.com/kotikbai-maker/DesktopCat.git
cd DesktopCat
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

Если PowerShell не даёт активировать `.venv`, можно запустить без активации:

```powershell
.\.venv\Scripts\python.exe main.py
```

Зависимости для запуска: только `PySide6`. Звуки и иконка уже лежат в `assets/`.

## Сборка `.exe` из исходников

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
build.bat
```

`build.bat` вызывает PyInstaller:

```bat
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name DesktopCat ^
    --icon "assets\icon.ico" ^
    --version-file "version_info.txt" ^
    --add-data "assets;assets" ^
    main.py
```

Готовый файл появится в `dist\DesktopCat.exe` и будет скопирован в корень проекта
как `DesktopCat.exe`.

Пересоздать звуки и иконку (если нужно изменить синтез):

```bat
python make_assets.py
```

Скрипт использует `numpy` и `Pillow` (входят в `requirements-dev.txt`).

## Структура проекта

```
DesktopCat/
├── main.py              — запуск, конфиг, трей, окно настроек, предпросмотр
├── cat_widget.py        — прозрачное окно котика, анимация, глажка, прыжок, меню
├── cat_render.py        — векторная отрисовка котика (QPainter)
├── palettes.py          — 6 цветовых схем
├── sound.py             — воспроизведение звуков через winsound
├── icons.py             — иконки-мордочки для списка раскрасок
├── make_assets.py       — генератор WAV-звуков и icon.ico
├── version_info.txt     — версия и метаданные Windows для exe
├── build.bat            — сборка exe через PyInstaller
├── requirements.txt     — зависимости для запуска
├── requirements-dev.txt — зависимости для сборки и генерации ассетов
├── assets/              — иконка и звуки (purr.wav, meow1-3.wav, icon.ico)
├── docs/                — скриншоты, RELEASING.md и шаблон workflow для GitHub Actions
├── CHANGELOG.md         — история версий
└── LICENSE              — лицензия MIT
```

## Релизы и версии

Актуальные версии публикуются на странице
**[Releases](https://github.com/kotikbai-maker/DesktopCat/releases)**.

В каждом релизе:

- `DesktopCat.exe` — готовое приложение одним файлом;
- `DesktopCat-vX.Y.Z-win64.zip` — архив с exe, README и лицензией;
- `SHA256SUMS.txt` — контрольные суммы SHA-256 для exe и архива;
- автоматические исходники GitHub (`Source code (zip)` / `tar.gz`).

Текущая версия — **v1.0.0** (см. [CHANGELOG.md](CHANGELOG.md)).

### Как выпустить новый релиз

1. Обновите версию в `main.py` (`APP_VERSION`), `version_info.txt` и `CHANGELOG.md`.
2. Соберите exe: `build.bat`.
3. Соберите архив и контрольные суммы (команды в [docs/RELEASING.md](docs/RELEASING.md)).
4. Закоммитьте изменения, поставьте тег и опубликуйте релиз через GitHub CLI:
   ```bat
   git tag v1.1.0
   git push origin main --tags
   gh release create v1.1.0 release\DesktopCat.exe release\DesktopCat-v1.1.0-win64.zip release\SHA256SUMS.txt --title "DesktopCat v1.1.0" --notes-file release\RELEASE_NOTES.md
   ```

В `docs/release-workflow.example.yml` лежит готовый шаблон GitHub Actions для автосборки
по тегу. Чтобы включить его, скопируйте файл в `.github/workflows/release.yml`
и запушьте (токену/аккаунту нужно право `workflow`).

Подробный чек-лист — в [docs/RELEASING.md](docs/RELEASING.md).

## Частые вопросы

**Котик не виден после запуска.**
Посмотрите в системный трей (стрелка «^» рядом с часами) — там должна быть иконка котика.
Кликните по ней → «Вернуть кота на место». Проверьте, не ушёл ли котик на другой монитор.

**Нет звука.**
Проверьте, что в настройках стоит галочка «Включить звуки» и в микшере громкости Windows
не отключён звук для DesktopCat.

**Котик постоянно прыгает.**
Короткий клик — это команда «испугаться». Чтобы погладить, зажмите кнопку и двигайте
мышью, не отпуская; после этого котик не прыгает.

**Windows или антивирус ругаются на exe.**
Это нормально для неподписанных PyInstaller-сборок. Проверьте SHA-256 по `SHA256SUMS.txt`
или соберите exe самостоятельно из исходников.

**Как удалить программу?**
Выход через трей → «Выход». Удалите `DesktopCat.exe`, ярлык из автозагрузки (если создавали)
и папку `%APPDATA%\DesktopCat`. Реестр программа не использует.

---

## English (short)

**DesktopCat** is a tiny Windows desktop pet: a transparent always-on-top cat drawn with
Qt/PySide6. Hold left mouse button and move over the cat to pet it — it purrs, closes its eyes
and shows floating hearts. A quick click makes it startled: it meows and jumps away from the
cursor. Six color schemes, mute toggle, tray icon, and editable settings.

**Install:** download `DesktopCat.exe` from the
[latest release](https://github.com/kotikbai-maker/DesktopCat/releases/latest) and run it
(Windows 10/11 x64, no Python required).

**Run from source:** `pip install -r requirements.txt` then `python main.py` (Python 3.11+).
**Build exe:** `pip install -r requirements-dev.txt` then `build.bat`.

## Лицензия

[MIT](LICENSE) © 2026 kotikbai-maker
