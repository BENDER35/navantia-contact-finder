# Navantia Contact Finder / Buscador de contactos Navantia

Script para localizar datos de contacto públicos y personas de referencia de Navantia a partir de páginas oficiales, y exportarlos a JSON/CSV.

Includes two implementations:
- **Linux (Java)**: `java-linux/` (no external dependencies, JDK 17+)
- **Windows (.NET)**: `windows-dotnet/` (.NET 8/10 SDK, runs on Windows; also runnable on Linux with dotnet)

> **Note / Nota**: This tool only extracts *publicly available* information from official Navantia pages (e.g. https://www.navantia.es). It does not bypass access controls or collect private data. Always verify data before use and respect Navantia's terms and applicable data-protection rules.

## What it extracts / Qué extrae
- Contact points: phones, emails (when publicly visible), locations/offices, official web/social links.
- Reference people: public leadership/committee names and roles from the official organigram page.

## Quick start (Linux / Java)

```bash
cd java-linux
./run.sh --out ../output
```

Offline mode (uses built-in reference data extracted from public pages, no network):

```bash
./run.sh --offline --out ../output
```

## Quick start (Windows / .NET)

```bat
cd windows-dotnet
dotnet run -- --out ..\output
```

Publish a Windows build:

```bat
cd windows-dotnet
publish-windows.bat
```

## Output
- `output/navantia_contacts.json`
- `output/navantia_contacts.csv`
- `output/navantia_people.csv`

## Options
- `--out DIR`  Output directory (default: `output`)
- `--url URL`  Add a source URL (repeatable). Defaults to official Navantia pages.
- `--offline`  Do not fetch; use built-in reference data.
- `--help`     Show help.

## Project structure
```
.
├── java-linux/              # Java version (Linux/cross-platform)
│   ├── src/NavantiaScraper.java
│   └── run.sh
├── windows-dotnet/          # .NET version (Windows)
│   ├── Program.cs
│   ├── NavantiaScraper.csproj
│   ├── run.bat
│   └── publish-windows.bat
├── docs/                    # Didactic guides (ES/EN/EU/AST)
├── output/                  # Generated results (after running)
└── README.md
```

## Guides / Guías
- [Guía didáctica (Español)](docs/guia_es.md)
- [Didactic guide (English)](docs/guide_en.md)
- [Gida didaktikoa (Euskara)](docs/gida_eu.md)
- [Guía didáutica (Bable/Asturianu)](docs/guia_ast.md)

## License
MIT (see `LICENSE`).
