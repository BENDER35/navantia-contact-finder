# Guía didáutica (Bable / Asturianu)

## 1. Oxetivu
Esta guía esplica cómo usar el script pa **alcontrar datos de contautu públicos y persones de referencia de Navantia** nes páxines oficiales y esportar los resultaos a ficheros JSON y CSV.

El proyeutu inclúi dos versiones:
- **Java (Linux/multiplataforma):** `java-linux/`
- **.NET (Windows):** `windows-dotnet/`

## 2. Requisitos
### Linux (Java)
- Java JDK 17 o superior (`java -version`, `javac -version`)
- Bash
- Accesu a internet (opcional si uses `--offline`)

### Windows (.NET)
- .NET SDK 8 o superior (`dotnet --version`)
- PowerShell o CMD
- Accesu a internet (opcional si uses `--offline`)

## 3. Cómo funciona (pasu a pasu)
1. **Recoyida de páxines**: descarga páxines públiques oficiales de Navantia (o usa mou ensin conexón).
2. **Llimpieza del HTML**: quita scripts/estilos y convierte'l HTML en testu llexible.
3. **Estraición**: busca patrones de:
   - Teléfonos (formatu español `+34 ...`)
   - Correos electrónicos (`mailto:` y testu)
   - Allugamientos/sedes (pallabres clave como Madrid, Ferrol, Cartagena, Badea de Cádiz)
   - Persones de referencia (nomes y cargos del organigrama públicu)
4. **Normalización y desduplicación**: unifica formatos y quita duplicaos.
5. **Esportación**: guarda los resultaos en `output/` como JSON y CSV.

## 4. Execución en Linux (Java)
```bash
cd java-linux
./run.sh --out ../output
```

Mou ensin conexón (datos de referencia integraos):
```bash
./run.sh --offline --out ../output
```

Amestar una URL concreta:
```bash
./run.sh --url https://www.navantia.es/es/quienes-somos/organigrama/ --out ../output
```

## 5. Execución en Windows (.NET)
```bat
cd windows-dotnet
dotnet run -- --out ..\output
```

Mou ensin conexón:
```bat
dotnet run -- --offline --out ..\output
```

Publicar versión pa Windows:
```bat
publish-windows.bat
```

## 6. Ficheros de salida
- `navantia_contacts.json`: estructura completa (fontes, contautos, persones, avisos).
- `navantia_contacts.csv`: tabla de contautos (tipu, valor, fonte, contestu).
- `navantia_people.csv`: tabla de persones de referencia (nome, cargu, organización, fonte).

## 7. Bones práutiques y llendes
- Usa namái información **pública** y respeta la normativa de protección de datos y les condiciones del sitiu.
- Verifica los datos enantes d'usalos.
- La estructura web de Navantia pue camudar; si falla la estraición, axusta los patrones o usa `--offline`.
- El script inclúi un conxuntu mínimu de datos públicos de referencia pa devolver siempre un resultáu útil.

## 8. Solución de problemes
- **`javac`/`java` nun s'atopa**: instala JDK y revisa'l `PATH`.
- **`dotnet` nun s'atopa**: instala .NET SDK.
- **Nun apaecen correos**: dalgunes webs escuenden correos; mira teléfonos/allugamientos o les fontes oficiales.
- **Fallu de rede**: prueba `--offline` o revisa proxy/firewall.
