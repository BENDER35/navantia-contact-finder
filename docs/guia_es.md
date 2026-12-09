# Guía didáctica (Español)

## 1. Objetivo
Esta guía explica cómo usar el script para **buscar datos de contacto públicos y personas de referencia de Navantia** en las páginas oficiales y exportar los resultados a archivos JSON y CSV.

El proyecto incluye dos versiones:
- **Java (Linux/cross-platform):** `java-linux/`
- **.NET (Windows):** `windows-dotnet/`

## 2. Requisitos
### Linux (Java)
- Java JDK 17 o superior (`java -version`, `javac -version`)
- Bash
- Acceso a internet (opcional si usas `--offline`)

### Windows (.NET)
- .NET SDK 8 o superior (`dotnet --version`)
- PowerShell o CMD
- Acceso a internet (opcional si usas `--offline`)

## 3. Cómo funciona (paso a paso)
1. **Recogida de páginas**: el script descarga páginas públicas oficiales de Navantia (o usa modo offline).
2. **Limpieza del HTML**: elimina scripts/estilos y convierte el HTML a texto legible.
3. **Extracción**: busca patrones de:
   - Teléfonos (formato español `+34 ...`)
   - Correos electrónicos (`mailto:` y texto)
   - Ubicaciones/sedes (líneas con palabras clave como Madrid, Ferrol, Cartagena, Bahía de Cádiz)
   - Personas de referencia (nombres y cargos del organigrama público)
4. **Normalización y deduplicado**: unifica formatos y elimina duplicados.
5. **Exportación**: guarda los resultados en `output/` como JSON y CSV.

## 4. Ejecución en Linux (Java)
```bash
cd java-linux
./run.sh --out ../output
```

Modo sin conexión (datos de referencia integrados):
```bash
./run.sh --offline --out ../output
```

Añadir una URL concreta:
```bash
./run.sh --url https://www.navantia.es/es/quienes-somos/organigrama/ --out ../output
```

## 5. Ejecución en Windows (.NET)
```bat
cd windows-dotnet
dotnet run -- --out ..\output
```

Modo sin conexión:
```bat
dotnet run -- --offline --out ..\output
```

Generar ejecutable/publicación para Windows:
```bat
publish-windows.bat
```

## 6. Salida generada
- `navantia_contacts.json`: estructura completa (fuentes, contactos, personas, avisos).
- `navantia_contacts.csv`: tabla de contactos (tipo, valor, fuente, contexto).
- `navantia_people.csv`: tabla de personas de referencia (nombre, cargo, organización, fuente).

## 7. Buenas prácticas y límites
- Usa solo información **pública** y respeta la normativa de protección de datos y las condiciones del sitio.
- Verifica los datos antes de usarlos comercialmente.
- La estructura web de Navantia puede cambiar; si falla la extracción, revisa los selectores/patrones o usa `--offline`.
- El script incluye un conjunto mínimo de datos de referencia públicos para que siempre devuelva un resultado útil.

## 8. Resolución de problemas
- **`javac`/`java` no encontrado**: instala JDK y revisa el `PATH`.
- **`dotnet` no encontrado**: instala .NET SDK.
- **Sin resultados de email**: algunas webs ocultan correos; revisa el JSON/CSV de teléfonos y ubicaciones o usa las fuentes oficiales mostradas.
- **Error de red**: prueba `--offline` o revisa proxy/firewall.
