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

---

## Aviso legal

- **Carácter no oficial:** Este proyecto es una iniciativa ciudadana e informativa, sin vinculación con la administración, organismo o empresa cuyos datos se recopilan. No es un canal oficial de atención ni de tramitación.
- **Veracidad y actualización:** Los datos proceden de fuentes públicas y oficiales cuando así se indica, pero pueden contener errores o quedar desactualizados sin previo aviso. Verifica siempre la información en la fuente oficial antes de cualquier uso oficial o relevante.
- **Datos personales:** Solo se incluyen datos de contacto públicos (cargos, teléfonos de centralita/servicios y webs institucionales). Si eres una persona afectada y quieres solicitar la corrección, actualización o eliminación de tus datos, abre un *issue* en este repositorio o contacta con la persona titular del proyecto. El tratamiento se realiza conforme al Reglamento (UE) 2016/679 (RGPD) y la Ley Orgánica 3/2018 (LOPDGDD).
- **Propiedad intelectual y reutilización:** El código se distribuye bajo la licencia indicada en `LICENSE`, si existe. Los datos y contenidos de terceros pertenecen a sus respectivos titulares y deben reutilizarse respetando las condiciones publicadas por cada fuente (por ejemplo, términos de *open data* o licencia ODbL cuando proceda).
- **Responsabilidad:** La persona autora no responde del uso que se haga de la información ni de los daños derivados de decisiones tomadas basándose en ella, ni de los contenidos de los sitios enlazados. El uso de este proyecto implica aceptar este aviso.
- **Emergencias y envío de currículums:** No utilices los teléfonos, correos electrónicos ni direcciones de este directorio para casos de emergencia ni para enviar tu currículum al departamento de recursos humanos de ningún organismo o empresa. En caso de emergencia llama al 112 o contacta directamente con el servicio oficial correspondiente, y para enviar tu currículum utiliza únicamente los canales oficiales de empleo de cada organismo o empresa. Este proyecto es solo un directorio informativo y no es un canal oficial de atención, tramitación ni selección de personal.

<!-- email-linkedin-v1.1.0 -->
## Búsqueda por correo y LinkedIn (v1.1.0, 2026-12-13)

Todas las bases de datos de esta serie aceptan búsqueda por correo electrónico y por cuenta de LinkedIn. Herramienta común sin dependencias:

```bash
python3 buscar_contactos.py --email texto
python3 buscar_contactos.py --linkedin empresa
python3 buscar_contactos.py --con-email
python3 buscar_contactos.py --con-linkedin
```

La columna `email_verificacion` indica el estado de cada correo (`ok_mx`, `sintaxis_ok_sin_mx`, `sintaxis_invalida`, `sin_correo_publicado`) y la columna `linkedin` contiene la página corporativa verificada cuando existe. Detalle por repositorio: `VERIFICACION_EMAIL_LINKEDIN_2026-12-13.md`.

---

## Versión para Linux de bajos recursos / equipos antiguos (release aparte)

Se publica una release separada **`v2026.12.20-lowres`** pensada para equipos con pocos recursos o hardware antiguo.

### Artefactos (según el proyecto)
- `*-linux-portable.zip` / `.tar.gz`: paquete portable para Linux (scripts/JAR/binarios incluidos cuando aplica).
- `*_all.deb` / `*_amd64.deb`: paquete Debian/Ubuntu.
- `*-windows-x64.zip`: ejecutable/paquete para Windows x64 (cuando aplica).
- `*-linux-x64.zip`, `*-linux-arm64.zip`, `*-linux-armhf.zip`: binarios Linux (cuando aplica).
- `*.jar`: ejecutable Java (requiere JRE 8+), opción ligera para equipos antiguos.

### Recomendaciones para equipos antiguos / bajos recursos
- Preferir el binario/script/ JAR más simple (menor RAM/CPU).
- En Linux usar `.deb` o el paquete portable `.tar.gz`.
- Evitar modos con historial completo o ejecución paralela masiva; usar opciones de límite cuando existan.
- No requiere GPU ni servicios en segundo plano.
