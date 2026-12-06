# SmartSorterPro

SmartSorterPro is a Windows-oriented Python desktop application
for intelligent file organization.

## Project versions

- SmartSorterPro v4: modular application architecture.
- SmartSorterPro v3: previous application version.
- Legacy root implementation: SmartSorterPro.py.

## Features

The project includes configurable file extensions, folder aliases,
date-based sorting categories, filename patterns, AI classification,
monitoring and duplicate detection settings.

## Requirements

- Windows
- Python
- Dependencies listed in SmartSorterPro_v4/requirements.txt

## Installation

Clone the repository:

```powershell
git clone https://github.com/tyanda/SmartSorterPro.git
cd SmartSorterPro
```

Install dependencies:

```powershell
python -m pip install -r SmartSorterPro_v4/requirements.txt
```

Run v4:

```powershell
python SmartSorterPro_v4/main.py
```

## Build

Build scripts and PyInstaller specifications are included.
Generated binaries and build directories are excluded from Git.

## Project structure

```text
SmartSorterPro/
├── SmartSorterPro.py
├── SmartSorterPro_v3/
├── SmartSorterPro_v4/
├── plans/
├── build.ps1
├── installer.iss
├── icon.ico
├── README.md
└── .gitignore
```

## License

No license has been assigned yet.
