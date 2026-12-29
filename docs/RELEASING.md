# Как выпускать релизы DesktopCat

В проекте используется [Semantic Versioning](https://semver.org/lang/ru/):
`MAJOR.MINOR.PATCH` — например, `v1.0.0`, `v1.1.0`, `v1.4.0`.

## Что лежит в релизе

- `DesktopCat.exe` — собранное приложение для Windows (x64, один файл).
- `DesktopCat-vX.Y.Z-win64.zip` — архив: `DesktopCat.exe`, `README.md`, `LICENSE`.
- `DesktopCat-vX.Y.Z.apk` — приложение для планшетов и телефонов Android (подписанный APK).
- `SHA256SUMS.txt` — контрольные суммы SHA-256 для exe, zip и APK.
- Исходники GitHub добавляет автоматически (`Source code (zip)` / `tar.gz`).

## Подготовка версии

1. Обновите номер версии:
   - `main.py` → `APP_VERSION = "X.Y.Z"`;
   - `version_info.txt` → `filevers`, `prodvers`, `FileVersion`, `ProductVersion`;
   - `android/AndroidManifest.xml` → `android:versionName="X.Y.Z"`, `android:versionCode`
     (схема `1XXYY`: 1.2.0 → `10200`, 1.3.0 → `10300`, 1.4.0 → `10400`);
   - `CHANGELOG.md` → добавьте раздел `## [X.Y.Z] — YYYY-MM-DD`.
2. Проверьте, что ассеты актуальны (`assets/`), при необходимости:
   ```bat
   python make_assets.py
   ```
   После пересоздания звуков скопируйте `assets\purr.wav`, `mrrp.wav`, `meow1-3.wav`
   в `android\res\raw\` — в Android-версии те же звуки.
3. Соберите и проверьте exe локально:
   ```bat
   build.bat
   DesktopCat.exe
   ```
   Проверьте глажку, прыжок, переноску с сальто, звук, смену раскраски и перезапуск.
4. Соберите APK (нужны JDK 17+ и Android SDK):
   ```bat
   build_apk.bat
   ```
   Готовый файл — `release\DesktopCat-vX.Y.Z.apk`. Проверьте его на планшете или
   эмуляторе: установку, глажку, тап-прыжок, переноску, сальто, настройки и поворот экрана.
   Ключ подписи (`%USERPROFILE%\.android\desktopcat.keystore`) не теряйте: обновления APK
   должны быть подписаны тем же ключом.
5. Закоммитьте изменения:
   ```bat
   git add .
   git commit -m "Release vX.Y.Z"
   git push origin main
   ```

## Вариант 1 — вручную с GitHub CLI

Основной способ — собрать релиз локально и опубликовать через `gh`:

```powershell
# 1. Сборка
build.bat
build_apk.bat

# 2. Подготовка файлов релиза
New-Item -ItemType Directory -Force release | Out-Null
Copy-Item DesktopCat.exe release\DesktopCat.exe -Force
Copy-Item README.md, LICENSE release\ -Force
Compress-Archive -Path release\DesktopCat.exe, release\README.md, release\LICENSE `
    -DestinationPath release\DesktopCat-v1.4.0-win64.zip -Force

$exeHash = (Get-FileHash release\DesktopCat.exe -Algorithm SHA256).Hash.ToLower()
$zipHash = (Get-FileHash release\DesktopCat-v1.4.0-win64.zip -Algorithm SHA256).Hash.ToLower()
$apkHash = (Get-FileHash release\DesktopCat-v1.4.0.apk -Algorithm SHA256).Hash.ToLower()
@(
    "DesktopCat.exe  $exeHash",
    "DesktopCat-v1.4.0-win64.zip  $zipHash",
    "DesktopCat-v1.4.0.apk  $apkHash"
) | Set-Content release\SHA256SUMS.txt -Encoding ascii

# 3. Проверка авторизации (один раз)
gh auth status
# если не авторизованы:
gh auth login

# 4. Тег и релиз
git tag v1.4.0
git push origin v1.4.0
gh release create v1.4.0 `
    release\DesktopCat.exe `
    release\DesktopCat-v1.4.0-win64.zip `
    release\DesktopCat-v1.4.0.apk `
    release\SHA256SUMS.txt `
    --title "DesktopCat v1.4.0" `
    --notes-file release\RELEASE_NOTES.md
```

Загрузка `DesktopCat.exe` (~49 МБ) и других файлов на GitHub может занять несколько минут —
это нормально, `gh release create` не завершится, пока все файлы не загрузятся. Пока идёт
загрузка, релиз виден как черновик; после завершения он публикуется автоматически.

Пример `release/RELEASE_NOTES.md`:

```markdown
## DesktopCat v1.4.0 — котик красивее и звучит как ASMR

### Что нового
- **Новая отрисовка котика (Windows и Android):** мягкие градиенты на ушах, глазах,
  теле, голове, хвосте и колокольчике, объёмные блики и искорка в глазах, пушистые
  щёчки и кончик хвоста, розовые подушечки на лапках, многослойная тень.
- **Больше живой анимации:** двойное моргание, независимые подёргивания ушей, наклон
  головы к курсору или пальцу, колыхание усов, «месение» лапок при глажке, дрожь
  мурчания, звёздочки-искорки при радости, танце и приземлении.
- **Мягкие ASMR-звуки:** тёплое мурчание с бесшовным циклом на 4 секунды, мягкие
  «мяу» и «мррр» — с плавной атакой, дыханием, лёгкой реверберацией и срезом высоких
  частот. Те же звуки в Android-версии.
- Глажка, прыжок, переноска с сальто, танец под музыку, 6 раскрасок, отключение звука —
  как раньше.

### Установка на Windows
1. Скачайте `DesktopCat.exe` (или архив `DesktopCat-v1.4.0-win64.zip`).
2. Запустите файл — установка и Python не нужны.
3. При предупреждении SmartScreen: «Подробнее» → «Выполнить в любом случае».

### Установка на планшет (Android 7.0+, танец — Android 10+)
1. Скачайте `DesktopCat-v1.4.0.apk` на планшет и откройте файл.
2. Разрешите установку из этого источника, если Android спросит.
3. Нажмите «Установить» и запустите DesktopCat.
4. Для танца под музыку: шестерёнка → «Танцевать под музыку на устройстве» → разрешите
   запись звука → «Начать» в системном окне.

### Контрольные суммы
Файл `SHA256SUMS.txt` прикреплён к релизу.
```

## Вариант 2 — автоматически (GitHub Actions, опционально)

В `docs/release-workflow.example.yml` лежит готовый workflow: он запускается при пуше
тега вида `v*`, ставит Python 3.11 и зависимости, пересоздаёт ассеты, собирает exe,
готовит ZIP и `SHA256SUMS.txt`, а затем публикует релиз через `softprops/action-gh-release`.
Сборка APK в workflow не входит — APK собирается локально (`build_apk.bat`) и
загружается в релиз вручную (`gh release upload`).

Чтобы включить его:

```bat
mkdir .github\workflows
copy docs\release-workflow.example.yml .github\workflows\release.yml
git add .github\workflows\release.yml
git commit -m "Add automated release workflow"
git push origin main
```

Для пуша файла в `.github/workflows/` токену GitHub CLI нужно право `workflow`:

```bat
gh auth refresh -h github.com -s workflow
```

Дальше релиз выпускается тегом:

```bat
git tag vX.Y.Z
git push origin vX.Y.Z
```

Прогресс виден на вкладке **Actions** репозитория. Через несколько минут релиз появится
на странице **Releases**.

## Черновик и правка релиза

Создать черновик:

```bat
gh release create v1.4.0 --draft --title "DesktopCat v1.4.0" --notes-file release\RELEASE_NOTES.md
```

Добавить файлы в существующий релиз:

```bat
gh release upload v1.4.0 release\DesktopCat.exe release\DesktopCat-v1.4.0-win64.zip release\DesktopCat-v1.4.0.apk release\SHA256SUMS.txt --clobber
```

Опубликовать черновик:

```bat
gh release edit v1.4.0 --draft=false
```

## Чек-лист перед публикацией

- [ ] Версия обновлена в `main.py`, `version_info.txt`, `android/AndroidManifest.xml`, `CHANGELOG.md`.
- [ ] `build.bat` отработал без ошибок; `DesktopCat.exe` запущен и проверен вручную.
- [ ] `build_apk.bat` отработал без ошибок; APK проверен на планшете или эмуляторе.
- [ ] Звуки в `android/res/raw/` совпадают с `assets/*.wav`.
- [ ] Тег `vX.Y.Z` указывает на нужный коммит.
- [ ] В релизе есть `DesktopCat.exe`, ZIP, APK и `SHA256SUMS.txt`.
- [ ] README и скриншоты актуальны.
