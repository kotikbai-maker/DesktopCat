# Как выпускать релизы DesktopCat

В проекте используется [Semantic Versioning](https://semver.org/lang/ru/):
`MAJOR.MINOR.PATCH` — например, `v1.0.0`, `v1.1.0`, `v1.2.0`.

## Что лежит в релизе

- `DesktopCat.exe` — собранное приложение (Windows x64, один файл).
- `DesktopCat-vX.Y.Z-win64.zip` — архив: `DesktopCat.exe`, `README.md`, `LICENSE`.
- `SHA256SUMS.txt` — контрольные суммы SHA-256 для exe и zip.
- Исходники GitHub добавляет автоматически (`Source code (zip)` / `tar.gz`).

## Подготовка версии

1. Обновите номер версии:
   - `main.py` → `APP_VERSION = "X.Y.Z"`;
   - `version_info.txt` → `filevers`, `prodvers`, `FileVersion`, `ProductVersion`;
   - `CHANGELOG.md` → добавьте раздел `## [X.Y.Z] — YYYY-MM-DD`.
2. Проверьте, что ассеты актуальны (`assets/`), при необходимости:
   ```bat
   python make_assets.py
   ```
3. Соберите и проверьте exe локально:
   ```bat
   build.bat
   DesktopCat.exe
   ```
   Проверьте глажку, прыжок, переноску с сальто, звук, смену раскраски и перезапуск.
4. Закоммитьте изменения:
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

# 2. Подготовка файлов релиза
New-Item -ItemType Directory -Force release | Out-Null
Copy-Item dist\DesktopCat.exe release\DesktopCat.exe -Force
Copy-Item README.md, LICENSE release\ -Force
Compress-Archive -Path release\DesktopCat.exe, release\README.md, release\LICENSE `
    -DestinationPath release\DesktopCat-v1.1.0-win64.zip -Force

$exeHash = (Get-FileHash release\DesktopCat.exe -Algorithm SHA256).Hash.ToLower()
$zipHash = (Get-FileHash release\DesktopCat-v1.1.0-win64.zip -Algorithm SHA256).Hash.ToLower()
@(
    "DesktopCat.exe  $exeHash",
    "DesktopCat-v1.1.0-win64.zip  $zipHash"
) | Set-Content release\SHA256SUMS.txt -Encoding ascii

# 3. Проверка авторизации (один раз)
gh auth status
# если не авторизованы:
gh auth login

# 4. Тег и релиз
git tag v1.1.0
git push origin v1.1.0
gh release create v1.1.0 `
    release\DesktopCat.exe `
    release\DesktopCat-v1.1.0-win64.zip `
    release\SHA256SUMS.txt `
    --title "DesktopCat v1.1.0" `
    --notes-file release\RELEASE_NOTES.md
```

Загрузка `DesktopCat.exe` (~37 МБ) и ZIP на GitHub может занять несколько минут — это
нормально, `gh release create` не завершится, пока все файлы не загрузятся. Пока идёт
загрузка, релиз виден как черновик; после завершения он публикуется автоматически.

Пример `release/RELEASE_NOTES.md`:

```markdown
## DesktopCat v1.1.0 — переноска, сальто и мягкие звуки

### Что умеет
- Глажка, прыжок от клика, 6 раскрасок и отключение звука.
- Переноска: потяните котика вверх — испуганная мордочка, свешенные лапки и хвост.
- Отпустите повыше — сальто и возвращение вниз; резкий рывок мышью — котик выскальзывает.
- Мягкие звуки: приглушённое мурчание, мягкие «мяу» и «мррр» при взятии на руки.

### Установка
1. Скачайте `DesktopCat.exe` (или архив `DesktopCat-v1.1.0-win64.zip`).
2. Запустите файл — установка и Python не нужны.
3. При предупреждении SmartScreen: «Подробнее» → «Выполнить в любом случае».

### Контрольные суммы
Файл `SHA256SUMS.txt` прикреплён к релизу.
```

## Вариант 2 — автоматически (GitHub Actions, опционально)

В `docs/release-workflow.example.yml` лежит готовый workflow: он запускается при пуше
тега вида `v*`, ставит Python 3.11 и зависимости, пересоздаёт ассеты, собирает exe,
готовит ZIP и `SHA256SUMS.txt`, а затем публикует релиз через `softprops/action-gh-release`.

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
gh release create v1.1.0 --draft --title "DesktopCat v1.1.0" --notes-file release\RELEASE_NOTES.md
```

Добавить файлы в существующий релиз:

```bat
gh release upload v1.1.0 release\DesktopCat.exe release\DesktopCat-v1.1.0-win64.zip release\SHA256SUMS.txt --clobber
```

Опубликовать черновик:

```bat
gh release edit v1.1.0 --draft=false
```

## Чек-лист перед публикацией

- [ ] Версия обновлена в `main.py`, `version_info.txt`, `CHANGELOG.md`.
- [ ] `build.bat` отработал без ошибок.
- [ ] `DesktopCat.exe` запущен и проверен вручную.
- [ ] Тег `vX.Y.Z` указывает на нужный коммит.
- [ ] В релизе есть `DesktopCat.exe`, ZIP и `SHA256SUMS.txt`.
- [ ] README и скриншоты актуальны.
