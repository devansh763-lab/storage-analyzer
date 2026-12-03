# Duplicate File Finder & Storage Analyzer

A Windows desktop application for content-verified duplicate file detection and storage consumption analysis. Built in Python with CustomTkinter, it safely inspects directories in read-only mode—never deleting, moving, or modifying original files—and exports structured CSV audit reports.

---

## Main Features

- **Native Folder Selection & Validation**: Choose any local directory via a native Windows folder dialog with upfront path and permission validation.
- **Recursive Filesystem Scanning**: Traverses directories and nested subfolders using `os.scandir`, skipping symbolic links to prevent cycles and handling permission/access errors gracefully without crashing.
- **Content-Based Duplicate Detection (SHA-256)**: Pre-filters files by exact byte size so unique-sized files are never hashed, then reads size-matched candidates in 64 KB chunks to compute SHA-256 digests. Identical files with different names or in different subfolders are grouped accurately.
- **Storage Consumption Analysis**: Calculates total scanned files, total storage consumed, duplicate groups, duplicate file count, redundant storage, and potentially recoverable space (retaining one copy per group).
- **Interactive Results Table**: Displays grouped duplicates with filename, human-readable size, full path, and SHA-256 hash, along with live search filtering, size-threshold filtering, and double-click **Show in Folder** support.
- **CSV Report Export**: Exports duplicate groups (group number, filename, full path, size in bytes, readable size, and SHA-256 hash) to CSV.
- **Responsive Background Execution**: Runs scanning and hashing in a daemon thread with `queue.Queue` GUI updates and safe cancellation via `threading.Event`.

---

## Technologies Used

- **Python 3.12** (compatible with Python 3.10+)
- **CustomTkinter** (`customtkinter`) for the desktop GUI
- **Tkinter `ttk.Treeview`** for fast, scrollable tabular results
- **`pathlib` & `os`** for cross-platform filesystem traversal
- **`hashlib`** for chunked SHA-256 hashing
- **`threading` & `queue`** for non-blocking background execution and thread-safe UI updates
- **`csv`** for structured report export
- **`logging`** (`RotatingFileHandler`) for persistent diagnostic logs
- **`unittest`** for automated testing

---

## Project Structure

```text
storage/
├── main.py                  # Application entry point
├── gui.py                   # CustomTkinter desktop interface & worker/queue bridge
├── scanner.py               # Recursive directory scanner & path validation
├── duplicate_detector.py    # Size pre-filtering & chunked SHA-256 duplicate detection
├── storage_analyzer.py      # Storage metrics calculation & byte formatting
├── report_generator.py      # CSV report exporter
├── logger_config.py         # Rotating file logger configuration
├── requirements.txt         # Python dependencies
├── README.md                # Project documentation
├── logs/                    # Runtime log files (created automatically)
└── tests/
    ├── __init__.py
    ├── test_scanner.py
    ├── test_duplicate_detector.py
    └── test_storage_analyzer.py
```

---

## Module Overview

- **`main.py`**: Initializes logging via `setup_logging()` and launches `DuplicateFinderApp`.
- **`logger_config.py`**: Configures a rotating file logger (`logs/duplicate_finder.log`, 2 MB max per file, 3 backups) under the `duplicate_finder` namespace.
- **`scanner.py`**: Provides `validate_directory()` and `scan_directory()`, returning `ScanResult` containing `ScannedFile` records and any `skipped_files` encountered due to permission or OS errors.
- **`duplicate_detector.py`**: Implements `compute_sha256()` (64 KB chunked reading) and `find_duplicates()`, returning sorted `DuplicateGroup` objects ordered by recoverable space descending.
- **`storage_analyzer.py`**: Implements `analyze_storage()` returning a `StorageSummary` dataclass and `format_bytes()` for human-readable units.
- **`report_generator.py`**: Implements `export_duplicates_to_csv()` to write UTF-8 CSV reports with standard headers.
- **`gui.py`**: Implements `DuplicateFinderApp` with a dark editorial Swiss layout (background `#151515`, panels `#202020`, surfaces `#292929`, warm cream text `#F2EFE8`, accent `#F04438`), a dynamic Scan Completion Summary, collapsible Duplicate Group Overview cards, a Detailed Duplicate Ledger, and thread-safe updates via `queue.Queue`.

---

## How Duplicate Detection Works

1. **Recursive Discovery**: `scan_directory()` walks the target folder using `os.scandir` (with `follow_symlinks=False`) to collect file names, paths, and byte sizes.
2. **Size Pre-Filtering**: `find_duplicates()` buckets all scanned files by `size`. Any file whose size is unique cannot have a content duplicate and is skipped immediately without reading its contents.
3. **Chunked SHA-256 Hashing**: Files sharing a size with at least one other file are hashed in 64 KB chunks via `hashlib.sha256()`.
4. **Grouping**: Files sharing both `(file_size, sha256_digest)` are grouped into `DuplicateGroup` instances (including 0-byte empty files if two or more exist).

---

## How Storage Calculations Work

For each `DuplicateGroup` containing $N \ge 2$ identical files of size $S$ bytes:

- **Retained Copy**: 1 copy ($S$ bytes) is considered the primary copy to keep.
- **Redundant Copies**: $N - 1$ copies.
- **Redundant / Recoverable Storage**: $(N - 1) \times S$ bytes.

Across the entire scan:

- **Total Storage**: Sum of sizes of all scanned files.
- **Duplicate Files**: Total number of files belonging to all duplicate groups.
- **Redundant / Recoverable Space**: Sum of $(N - 1) \times S$ across all duplicate groups.

---

## Installation & Running

1. **Ensure Python 3.10+ is installed** (with Tkinter support, included in standard Windows Python installers).
2. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```
3. **Run the application** (with the 10-second 3D cinematic intro, or pass `--no-intro` to open the dashboard directly):
   ```powershell
   python main.py
   python main.py --no-intro
   ```

---

## Running Automated Tests

All tests use temporary directories (`tempfile.TemporaryDirectory`) and never touch personal files.

```powershell
python -m unittest discover -s tests -v
```

---

## Packaging as a Windows Executable (PyInstaller)

To distribute the application as a standalone `.exe` on Windows:

1. **Install PyInstaller**:
   ```powershell
   pip install pyinstaller
   ```
2. **Build the executable** (including CustomTkinter assets and the offline `intro/` 3D assets):
   ```powershell
   pyinstaller --noconfirm --onefile --windowed --name "DuplicateFileFinder" --collect-all customtkinter --add-data "intro;intro" main.py
   ```
3. **Locate the output**:
   The standalone executable will be created at `dist\DuplicateFileFinder.exe`.

---

## Safety Guarantee

This application performs **read-only** analysis. It never deletes, moves, renames, or modifies any scanned files.
