# Didactic Guide (English)

## 1. Goal
This guide explains how to use the script to **find public Navantia contact details and reference people** from official pages and export the results to JSON and CSV files.

The project includes two versions:
- **Java (Linux/cross-platform):** `java-linux/`
- **.NET (Windows):** `windows-dotnet/`

## 2. Requirements
### Linux (Java)
- Java JDK 17+ (`java -version`, `javac -version`)
- Bash
- Internet access (optional if you use `--offline`)

### Windows (.NET)
- .NET SDK 8+ (`dotnet --version`)
- PowerShell or CMD
- Internet access (optional if you use `--offline`)

## 3. How it works (step by step)
1. **Page collection**: downloads official public Navantia pages (or uses offline mode).
2. **HTML cleanup**: removes scripts/styles and converts HTML to readable text.
3. **Extraction**: finds patterns for:
   - Phone numbers (Spanish `+34 ...` format)
   - Emails (`mailto:` and plain text)
   - Locations/offices (keyword-based lines such as Madrid, Ferrol, Cartagena, Bay of Cádiz)
   - Reference people (names and roles from the public organigram)
4. **Normalization & deduplication**: unifies formats and removes duplicates.
5. **Export**: writes results to `output/` as JSON and CSV.

## 4. Run on Linux (Java)
```bash
cd java-linux
./run.sh --out ../output
```

Offline mode (built-in reference data):
```bash
./run.sh --offline --out ../output
```

Add a specific URL:
```bash
./run.sh --url https://www.navantia.es/es/quienes-somos/organigrama/ --out ../output
```

## 5. Run on Windows (.NET)
```bat
cd windows-dotnet
dotnet run -- --out ..\output
```

Offline mode:
```bat
dotnet run -- --offline --out ..\output
```

Publish a Windows build:
```bat
publish-windows.bat
```

## 6. Output files
- `navantia_contacts.json`: full structure (sources, contacts, people, warnings).
- `navantia_contacts.csv`: contact table (type, value, source, context).
- `navantia_people.csv`: reference people table (name, role, organization, source).

## 7. Good practices and limits
- Use only **public** information and respect data-protection rules and site terms.
- Verify data before commercial use.
- Navantia's website structure may change; if extraction fails, adjust patterns or use `--offline`.
- The script includes a small built-in public baseline so it always returns a useful result.

## 8. Troubleshooting
- **`javac`/`java` not found**: install a JDK and check `PATH`.
- **`dotnet` not found**: install the .NET SDK.
- **No emails found**: some sites hide emails; check phones/locations in the outputs or the official source pages.
- **Network error**: try `--offline` or check proxy/firewall.
