# Gida didaktikoa (Euskara)

## 1. Helburua
Gida honek azaltzen du nola erabili scripta **Navantiaren kontaktu-datu publikoak eta erreferentziazko pertsonak** bilatzeko orrialde ofizialetatik, eta emaitzak JSON eta CSV fitxategietara esportatzeko.

Proiektuak bi bertsio ditu:
- **Java (Linux/plataforma anitzekoa):** `java-linux/`
- **.NET (Windows):** `windows-dotnet/`

## 2. Baldintzak
### Linux (Java)
- Java JDK 17 edo berriagoa (`java -version`, `javac -version`)
- Bash
- Internet sarbidea (aukerakoa `--offline` erabiltzen baduzu)

### Windows (.NET)
- .NET SDK 8 edo berriagoa (`dotnet --version`)
- PowerShell edo CMD
- Internet sarbidea (aukerakoa `--offline` erabiltzen baduzu)

## 3. Nola funtzionatzen duen (urratsez urrats)
1. **Orrien bilketa**: Navantiaren orrialde publiko ofizialak deskargatzen ditu (edo lineaz kanpoko modua erabiltzen du).
2. **HTML garbiketa**: script-ak/estiloak kendu eta HTMLa testu irakurgarri bihurtzen du.
3. **Erauzi**: honako patroi hauek bilatzen ditu:
   - Telefonoak (Espainiako `+34 ...` formatua)
   - Posta elektronikoak (`mailto:` eta testu arrunta)
   - Kokapenak/egoitzak (gako-hitzak: Madrid, Ferrol, Cartagena, Cadizko Badia, etab.)
   - Erreferentziazko pertsonak (organigrama publikoko izenak eta karguak)
4. **Normalizazioa eta bikoiztuak kentzea**: formatuak bateratu eta bikoiztuak ezabatzen ditu.
5. **Esportazioa**: emaitzak `output/` karpetan gordetzen ditu JSON eta CSV formatuan.

## 4. Linuxen exekutatu (Java)
```bash
cd java-linux
./run.sh --out ../output
```

Lineaz kanpoko modua (barneko erreferentzia-datuak):
```bash
./run.sh --offline --out ../output
```

URL zehatz bat gehitu:
```bash
./run.sh --url https://www.navantia.es/es/quienes-somos/organigrama/ --out ../output
```

## 5. Windowsen exekutatu (.NET)
```bat
cd windows-dotnet
dotnet run -- --out ..\output
```

Lineaz kanpoko modua:
```bat
dotnet run -- --offline --out ..\output
```

Windows-erako bertsioa argitaratu:
```bat
publish-windows.bat
```

## 6. Sortutako irteerak
- `navantia_contacts.json`: egitura osoa (iturriak, kontaktuak, pertsonak, abisuak).
- `navantia_contacts.csv`: kontaktuen taula (mota, balioa, iturria, testuingurua).
- `navantia_people.csv`: erreferentziazko pertsonen taula (izena, kargua, erakundea, iturria).

## 7. Praktika onak eta mugak
- Erabili soilik informazio **publikoa** eta errespetatu datuen babesaren arauak eta webgunearen baldintzak.
- Egiaztatu datuak erabili aurretik.
- Navantiaren web-egitura aldatu daiteke; erauzketak huts egiten badu, egokitu patroiak edo erabili `--offline`.
- Scriptak oinarrizko datu publiko minimoak ditu, beti emaitza erabilgarria emateko.

## 8. Arazoen konponketa
- **`javac`/`java` ez da aurkitzen**: instalatu JDK eta egiaztatu `PATH`.
- **`dotnet` ez da aurkitzen**: instalatu .NET SDK.
- **Ez da emailik aurkitu**: webgune batzuek emailak ezkutatzen dituzte; begiratu telefono/kokapen irteerak edo iturri ofizialak.
- **Sare-errorea**: probatu `--offline` edo egiaztatu proxy/firewall-a.
