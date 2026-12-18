# FileSorting

(ENG)

A small Python utility for sorting photos and videos into folders based on capture/creation date metadata.

(RU)

Небольшая утилита на Python для сортировки фото и видео по папкам на основе даты съёмки/создания.

## Description (ENG)

FileSorting scans a folder containing photo and video files, detects each file's date from metadata, and organizes files into directories named in the `Month Year` format (for example, `March 2024`).

### Features

- Accepts an input folder path (CLI argument or interactive prompt).
- Supports common photo and video formats (`.jpg`, `.png`, `.heic`, `.mp4`, `.mov`, `.mkv`, etc.).
- Detects file date:
  - for photos: from EXIF metadata (`DateTimeOriginal` / `DateTimeDigitized` / `DateTime`) when Pillow is available;
  - fallback: filesystem creation/modification time.
- Moves files into folders named `Month Year` according to metadata.
- Handles duplicates: files with identical content (SHA-256) are treated as duplicates; the first file is sorted normally, and duplicates are moved to the `duplicates` folder.
- Prints a summary report after sorting:
  - total number of files found;
  - which folders files were sorted into;
  - how many files are in each folder.

### Requirements

- Python 3.9+
- Optional: [Pillow](https://pypi.org/project/pillow/) for photo EXIF metadata reading

```bash
pip install Pillow
```

### Usage

```bash
python3 sorter.py /path/to/folder
```

Dry run (no files are moved):

```bash
python3 sorter.py /path/to/folder --dry-run
```

### Example output

```text
Sorting complete.
Total media files found: 12
Sorted files: 10
Duplicates moved: 2

Files per folder:
  - December 2023: 3
  - March 2024: 7
  - duplicates: 2
```

## Описание (RU)

Программа принимает на вход папку с файлами (фото и видео), определяет дату каждого файла по метаданным и раскладывает файлы по каталогам формата:

```text
Month Year
```

Например: `March 2024`, `December 2023`.

Имя папки соответствует месяцу и году, извлечённым из метаданных файла.

## Возможности

- Принимает путь к директории с фото/видео (аргумент командной строки или интерактивный ввод).
- Обрабатывает распространённые форматы изображений и видео (`.jpg`, `.png`, `.heic`, `.mp4`, `.mov`, `.mkv` и др.).
- Определяет дату файла:
  - для фото — из EXIF (`DateTimeOriginal` / `DateTimeDigitized` / `DateTime`) при наличии Pillow;
  - если метаданные недоступны — по дате файла в файловой системе.
- Создаёт папки вида `Month Year` и перемещает в них соответствующие файлы.
- Обрабатывает дубликаты: файлы с одинаковым содержимым (SHA-256) считаются дубликатами, один экземпляр сортируется, а повторный помещается в папку `duplicates`.
- После завершения выводит отчёт:
  - сколько файлов найдено всего;
  - в какие папки были отсортированы файлы;
  - сколько файлов оказалось в каждой папке.

## Требования

- Python 3.9+
- Опционально: [Pillow](https://pypi.org/project/pillow/) для чтения EXIF-метаданных фото

Установка Pillow (опционально):

```bash
pip install Pillow
```

## Использование

```bash
python3 sorter.py /путь/к/папке
```

Если путь не передан аргументом, программа запросит его в интерактивном режиме.

### Режим проверки без перемещения

```bash
python3 sorter.py /путь/к/папке --dry-run
```

В режиме `--dry-run` программа показывает, какие действия будут выполнены, но не перемещает файлы.

## Пример вывода

```text
Sorting complete.
Total media files found: 12
Sorted files: 10
Duplicates moved: 2

Files per folder:
  - December 2023: 3
  - March 2024: 7
  - duplicates: 2
```

## Логика обработки дубликатов

Дубликаты определяются по хэшу содержимого файла (SHA-256). Первый найденный файл сортируется в папку по дате, а последующие файлы с тем же содержимым перемещаются в папку `duplicates`.

## Примечания

- Сортировка выполняется только для файлов в указанной директории (без рекурсивного обхода вложенных папок).
- Если в целевой папке уже существует файл с таким же именем, к имени добавляется суффикс `(1)`, `(2)` и т. д.
- При отсутствии EXIF-метаданных используется дата из файловой системы (время создания/изменения).
