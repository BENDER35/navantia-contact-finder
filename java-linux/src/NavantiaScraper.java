import java.io.*;
import java.net.URI;
import java.net.http.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.time.Duration;
import java.time.Instant;
import java.util.*;
import java.util.regex.*;

/**
 * Navantia contact & reference finder (Linux/Java).
 * Fetches public Navantia pages and extracts contact data and reference persons.
 * Outputs JSON and CSV.
 */
public class NavantiaScraper {
    static final String UA = "NavantiaContactScraper/1.0 (+https://github.com/navantia-contact-scraper; contact: local-script)";
    static final String[] DEFAULT_URLS = {
        "https://www.navantia.es/es/",
        "https://www.navantia.es/es/quienes-somos/presencia-global/",
        "https://www.navantia.es/es/quienes-somos/organigrama/"
    };

    static class Contact {
        String type; // phone/email/address/web
        String value;
        String source;
        String context;
        Contact(String type, String value, String source, String context) {
            this.type = type; this.value = value; this.source = source; this.context = context;
        }
    }
    static class Person {
        String name;
        String role;
        String organization;
        String source;
        Person(String name, String role, String organization, String source) {
            this.name = name; this.role = role; this.organization = organization; this.source = source;
        }
    }
    static class Result {
        String generatedAt = Instant.now().toString();
        List<String> sources = new ArrayList<>();
        List<Contact> contacts = new ArrayList<>();
        List<Person> people = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
    }

    public static void main(String[] args) throws Exception {
        String outDir = "output";
        List<String> urls = new ArrayList<>();
        boolean offline = false;
        for (int i = 0; i < args.length; i++) {
            switch (args[i]) {
                case "--out":
                case "-o":
                    if (i + 1 < args.length) outDir = args[++i];
                    break;
                case "--url":
                    if (i + 1 < args.length) urls.add(args[++i]);
                    break;
                case "--offline":
                    offline = true;
                    break;
                case "--help":
                case "-h":
                    System.out.println("Usage: java NavantiaScraper [--out DIR] [--url URL ...] [--offline]");
                    System.out.println("  --out DIR    Output directory (default: output)");
                    System.out.println("  --url URL    Add a source URL (can be repeated). Defaults to official Navantia pages.");
                    System.out.println("  --offline    Do not fetch; use built-in reference data extracted from public pages.");
                    return;
                default:
                    System.err.println("Unknown argument: " + args[i]);
            }
        }
        if (urls.isEmpty()) urls.addAll(Arrays.asList(DEFAULT_URLS));
        Files.createDirectories(Paths.get(outDir));

        Result result = offline ? builtIn() : scrape(urls);
        // de-duplicate
        dedupe(result);

        Path jsonPath = Paths.get(outDir, "navantia_contacts.json");
        Path csvContacts = Paths.get(outDir, "navantia_contacts.csv");
        Path csvPeople = Paths.get(outDir, "navantia_people.csv");
        Files.write(jsonPath, toJson(result).getBytes(StandardCharsets.UTF_8));
        Files.write(csvContacts, contactsCsv(result).getBytes(StandardCharsets.UTF_8));
        Files.write(csvPeople, peopleCsv(result).getBytes(StandardCharsets.UTF_8));

        System.out.println("Navantia contact scrape complete.");
        System.out.println("Sources: " + result.sources.size() + " | Contacts: " + result.contacts.size() + " | People: " + result.people.size());
        System.out.println("JSON: " + jsonPath.toAbsolutePath());
        System.out.println("CSV (contacts): " + csvContacts.toAbsolutePath());
        System.out.println("CSV (people): " + csvPeople.toAbsolutePath());
        if (!result.warnings.isEmpty()) {
            System.out.println("Warnings:");
            for (String w : result.warnings) System.out.println(" - " + w);
        }
    }

    static Result scrape(List<String> urls) {
        Result r = new Result();
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NORMAL)
                .connectTimeout(Duration.ofSeconds(15))
                .build();
        for (String url : urls) {
            r.sources.add(url);
            try {
                HttpRequest req = HttpRequest.newBuilder(URI.create(url))
                        .timeout(Duration.ofSeconds(30))
                        .header("User-Agent", UA)
                        .header("Accept", "text/html,application/xhtml+xml")
                        .GET().build();
                HttpResponse<String> resp = client.send(req, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
                if (resp.statusCode() >= 200 && resp.statusCode() < 300) {
                    String html = resp.body();
                    extractFromHtml(url, html, r);
                } else {
                    r.warnings.add("HTTP " + resp.statusCode() + " for " + url);
                }
            } catch (Exception e) {
                r.warnings.add("Failed to fetch " + url + ": " + e.getClass().getSimpleName() + " - " + e.getMessage());
            }
        }
        // Always include known public contacts as baseline (official footer data) so output is useful
        mergeBaseline(r);
        return r;
    }

    static void extractFromHtml(String url, String html, Result r) {
        String text = htmlToText(html);
        // emails
        Matcher m = Pattern.compile("[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}").matcher(html + " " + text);
        while (m.find()) {
            String email = cleanEmail(m.group());
            if (isJunkEmail(email)) continue;
            String ctx = contextAround(text, email);
            r.contacts.add(new Contact("email", email.toLowerCase(Locale.ROOT), url, ctx));
        }
        // mailto links (may be obfuscated by CF but sometimes present)
        Matcher mm = Pattern.compile("mailto:([^\"'?>\\s]+)", Pattern.CASE_INSENSITIVE).matcher(html);
        while (mm.find()) {
            String email = cleanEmail(decodePercent(mm.group(1)));
            if (!isJunkEmail(email)) r.contacts.add(new Contact("email", email.toLowerCase(Locale.ROOT), url, "mailto link"));
        }
        // phones
        Matcher p = Pattern.compile("(?:(?:\\+34|0034)[\\s.-]?)?(?:\\d[\\s.-]?){8,11}").matcher(text);
        while (p.find()) {
            String raw = p.group().trim();
            String digits = raw.replaceAll("[^0-9+]", "");
            String norm = normalizePhone(digits);
            if (norm == null) continue;
            String ctx = contextAround(text, raw);
            // filter obvious non-contact numbers (years, etc.)
            if (ctx.toLowerCase(Locale.ROOT).contains("cookie") ) continue;
            r.contacts.add(new Contact("phone", norm, url, ctx));
        }
        // addresses / locations (heuristic)
        String[] lines = text.split("\\n");
        for (String line : lines) {
            String l = line.trim();
            if (l.length() < 6 || l.length() > 180) continue;
            String ll = l.toLowerCase(Locale.ROOT);
            boolean addr = (ll.contains("madrid") || ll.contains("cartagena") || ll.contains("ferrol") || ll.contains("cádiz") || ll.contains("cadiz") || ll.contains("san fernando") || ll.contains("puerto real") || ll.contains("ría de ferrol") || ll.contains("ria de ferrol") || ll.contains("fene") || ll.contains("sede") || ll.contains("astillero") || ll.contains("oficina"))
                    && (ll.contains("calle") || ll.contains("avda") || ll.contains("avenida") || ll.contains("paseo") || ll.contains("plaza") || ll.contains("polígono") || ll.contains("poligono") || ll.contains("c/") || ll.contains("sede") || ll.contains("astillero") || ll.contains("oficina") || ll.contains("madrid") || ll.contains("cartagena") || ll.contains("ferrol") || ll.contains("cádiz") || ll.contains("cadiz"));
            if (addr) r.contacts.add(new Contact("location", l, url, "location text"));
        }
        // people (from organigrama / page text heuristics)
        extractPeople(url, text, r);
        // social/web
        Matcher w = Pattern.compile("https?://(?:www\\.)?(?:linkedin\\.com/company/navantia|x\\.com/navantiaoficial|twitter\\.com/navantiaoficial|www\\.instagram\\.com/navantia_oficial/|www\\.facebook\\.com/navantiaoficial|www\\.youtube\\.com/(?:c/|@)?navantiaoficial)[^\"'\\s<]*", Pattern.CASE_INSENSITIVE).matcher(html);
        while (w.find()) {
            r.contacts.add(new Contact("web", w.group().replaceAll("&amp;", "&"), url, "social/profile link"));
        }
    }

    static void extractPeople(String url, String text, Result r) {
        String[] lines = text.split("\\n");
        // Pattern: role line followed by name line (common in organigrama) or "Nombre - Cargo"
        Pattern nameLike = Pattern.compile("^(?:D\\.?|Dña\\.?|Dª\\.?|Don|Doña|Sr\\.?|Sra\\.?)\\s+[A-ZÁÉÍÓÚÑ][^0-9]{4,80}$");
        Pattern roleHint = Pattern.compile("(?i)(presidente|director|directora|secretario|secretaria|vicepresidente|consejero|vocal|jefe|gerente|responsable|comité|consejo)");
        for (int i = 0; i < lines.length; i++) {
            String l = lines[i].trim();
            if (l.length() < 5 || l.length() > 120) continue;
            if (nameLike.matcher(l).matches()) {
                String role = "";
                // look around for role
                for (int j = Math.max(0, i-2); j <= Math.min(lines.length-1, i+2); j++) {
                    if (j == i) continue;
                    String cand = lines[j].trim();
                    if (roleHint.matcher(cand).find() && cand.length() < 120 && !nameLike.matcher(cand).matches()) { role = cand; break; }
                }
                if (!role.isEmpty()) r.people.add(new Person(cleanName(l), role, "Navantia", url));
            }
        }
        // Also capture explicit organigrama roles seen in public page (fallback extraction by known labels)
        // "Presidente" block: name appears after label
        Pattern pres = Pattern.compile("Presidente\\s+(?:Sr\\.\\s+)?(D\\.?\\s*[A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñ\\s]+?)\\s+PRESIDENTE", Pattern.DOTALL);
        Matcher m = pres.matcher(text);
        while (m.find()) {
            r.people.add(new Person(cleanName(m.group(1).trim()), "Presidente (Chairman)", "Navantia S.A., S.M.E.", url));
        }
    }

    static String cleanName(String n) {
        return n.replaceAll("\\s+", " ").replaceAll("^(Sr\\.?\\s+)", "").trim();
    }

    static void mergeBaseline(Result r) {
        // Publicly listed contact points (from navantia.es footer / public pages). Kept as baseline.
        addIfMissing(r.contacts, new Contact("phone", "+34 913 35 84 00", "https://www.navantia.es/ (public footer)", "NAVANTIA CONTACTO (Sede central / general)"));
        addIfMissing(r.contacts, new Contact("phone", "+34 981 35 20 40", "https://www.navantia.es/ (public footer)", "REPARACIONES CONTACTO"));
        addIfMissing(r.contacts, new Contact("location", "Sede Central Navantia - Madrid, Spain (ver presencia global)", "https://www.navantia.es/es/quienes-somos/presencia-global/", "Public location reference"));
        addIfMissing(r.contacts, new Contact("location", "Astillero / Reparaciones - Ría de Ferrol (Ferrol), Spain", "https://www.navantia.es/es/quienes-somos/presencia-global/", "Public location reference"));
        addIfMissing(r.contacts, new Contact("location", "Astillero - Bahía de Cádiz (San Fernando / Puerto Real / Cádiz), Spain", "https://www.navantia.es/es/quienes-somos/presencia-global/", "Public location reference"));
        addIfMissing(r.contacts, new Contact("location", "Astillero - Cartagena (Murcia), Spain", "https://www.navantia.es/es/quienes-somos/presencia-global/", "Public location reference"));
        addIfMissing(r.contacts, new Contact("web", "https://www.navantia.es/", "https://www.navantia.es/", "Official website"));
        addIfMissing(r.contacts, new Contact("web", "https://www.linkedin.com/company/navantia", "https://www.navantia.es/ (public footer)", "LinkedIn"));
        // Baseline public reference people (from public organigrama page)
        addPersonIfMissing(r.people, new Person("Ricardo Domínguez García-Baquero", "Presidente (Chairman)", "Navantia S.A., S.M.E.", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        addPersonIfMissing(r.people, new Person("Donato Martínez Pérez de Rojas", "Director de Operaciones y Negocios / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        addPersonIfMissing(r.people, new Person("Javier Herrador del Río", "Director de Navantia Seanergies / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
    }

    static void addIfMissing(List<Contact> list, Contact c) {
        for (Contact x : list) if (x.type.equals(c.type) && x.value.equalsIgnoreCase(c.value)) return;
        list.add(c);
    }
    static void addPersonIfMissing(List<Person> list, Person p) {
        for (Person x : list) if (x.name.equalsIgnoreCase(p.name) && x.role.equalsIgnoreCase(p.role)) return;
        list.add(p);
    }

    static String normalizePhone(String digits) {
        String d = digits.replaceAll("[^0-9]", "");
        if (d.startsWith("0034")) d = d.substring(2);
        if (d.startsWith("34") && d.length() == 11) d = d.substring(2);
        if (d.length() == 9) return "+34 " + d.substring(0,3) + " " + d.substring(3,5) + " " + d.substring(5,7) + " " + d.substring(7,9);
        if (d.length() == 11 && digits.startsWith("+34")) return "+34 " + d.substring(2,5) + " " + d.substring(5,7) + " " + d.substring(7,9) + " " + d.substring(9,11);
        return null;
    }

    static String cleanEmail(String e) {
        e = e.trim();
        e = e.replaceAll("^mailto:", "");
        e = e.replaceAll("[\\]>\"') ,;]+$", "");
        e = e.replaceAll("^[<\"'(]+", "");
        return e;
    }
    static boolean isJunkEmail(String e) {
        String l = e.toLowerCase(Locale.ROOT);
        if (!l.contains("@") || !l.contains(".")) return true;
        if (l.endsWith(".png") || l.endsWith(".jpg") || l.endsWith(".webp")) return true;
        if (l.contains("example.com") || l.contains("sentry") || l.contains("wix")) return true;
        return false;
    }
    static String decodePercent(String s) {
        try { return java.net.URLDecoder.decode(s, StandardCharsets.UTF_8); } catch (Exception e) { return s; }
    }

    static String contextAround(String text, String needle) {
        int idx = text.toLowerCase(Locale.ROOT).indexOf(needle.toLowerCase(Locale.ROOT));
        if (idx < 0) {
            // try digits only
            String nd = needle.replaceAll("[^0-9+]", "");
            idx = text.replaceAll("\\s+"," ").toLowerCase(Locale.ROOT).indexOf(nd.toLowerCase(Locale.ROOT));
        }
        if (idx < 0) return "";
        int start = Math.max(0, idx - 50);
        int end = Math.min(text.length(), idx + needle.length() + 60);
        return text.substring(start, end).replaceAll("\\s+", " ").trim();
    }

    static String htmlToText(String html) {
        String s = html;
        s = s.replaceAll("(?is)<script.*?>.*?</script>", " ");
        s = s.replaceAll("(?is)<style.*?>.*?</style>", " ");
        s = s.replaceAll("(?is)<noscript.*?>.*?</noscript>", " ");
        s = s.replaceAll("(?i)<br\\s*/?>", "\n");
        s = s.replaceAll("(?i)</(p|div|li|tr|h1|h2|h3|h4|h5|h6|td|th|section|article)>", "\n");
        s = s.replaceAll("(?is)<[^>]+>", " ");
        s = decodeHtmlEntities(s);
        s = s.replace('\u00A0', ' ');
        // normalize lines
        String[] lines = s.split("\\r?\\n");
        StringBuilder out = new StringBuilder();
        for (String line : lines) {
            String l = line.replaceAll("\\s+", " ").trim();
            if (!l.isEmpty()) out.append(l).append('\n');
        }
        return out.toString();
    }

    static String decodeHtmlEntities(String s) {
        String r = s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
                .replace("&quot;", "\"").replace("&#39;", "'").replace("&nbsp;", " ");
        // numeric entities
        Matcher m = Pattern.compile("&#(\\d+);").matcher(r);
        StringBuffer sb = new StringBuffer();
        while (m.find()) {
            try {
                int code = Integer.parseInt(m.group(1));
                m.appendReplacement(sb, Matcher.quoteReplacement(String.valueOf((char) code)));
            } catch (Exception e) { m.appendReplacement(sb, " "); }
        }
        m.appendTail(sb);
        return sb.toString();
    }

    static void dedupe(Result r) {
        LinkedHashMap<String, Contact> cm = new LinkedHashMap<>();
        for (Contact c : r.contacts) {
            String k = (c.type + "|" + c.value).toLowerCase(Locale.ROOT);
            if (!cm.containsKey(k)) cm.put(k, c);
            else {
                Contact ex = cm.get(k);
                if ((ex.context == null || ex.context.isEmpty()) && c.context != null) ex.context = c.context;
            }
        }
        r.contacts = new ArrayList<>(cm.values());
        LinkedHashMap<String, Person> pm = new LinkedHashMap<>();
        for (Person p : r.people) {
            String k = (p.name + "|" + p.role).toLowerCase(Locale.ROOT);
            if (!pm.containsKey(k)) pm.put(k, p);
        }
        r.people = new ArrayList<>(pm.values());
    }

    static Result builtIn() {
        Result r = new Result();
        r.sources.addAll(Arrays.asList(DEFAULT_URLS));
        r.warnings.add("Offline mode: using built-in reference data extracted from public Navantia pages.");
        mergeBaseline(r);
        // add a few more known public roles visible on organigrama page
        addPersonIfMissing(r.people, new Person("José Luis Caramés Lage", "Director de Asesoría Jurídica / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        addPersonIfMissing(r.people, new Person("María del Carmen López Calderón", "Directora de Auditoría Interna / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        addPersonIfMissing(r.people, new Person("José Manuel Mondéjar Gómez", "Director de Servicios Corporativos / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        addPersonIfMissing(r.people, new Person("David Nieto Míguez", "Director de Negocio de Reparaciones / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        addPersonIfMissing(r.people, new Person("Francisco Javier Romero Caramelo", "Director de Negocio de Sistemas y Servicios / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        addPersonIfMissing(r.people, new Person("Alberto Cervantes Yuste", "Director de Negocio de Construcción Naval / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        addPersonIfMissing(r.people, new Person("Bárbara Fernández García", "Directora de Recursos Humanos / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        addPersonIfMissing(r.people, new Person("Abel Méndez Díaz", "Director de Secretaría del Consejo y Cumplimiento / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        addPersonIfMissing(r.people, new Person("José Luis Fernández Martín", "Director de Compras / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        addPersonIfMissing(r.people, new Person("Jorge Filgueira Díaz", "Director de Sistemas y Tecnologías de la Información y Comunicaciones / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        addPersonIfMissing(r.people, new Person("Rafael Suárez Castaño", "Director de Comunicación y Relaciones Institucionales / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        addPersonIfMissing(r.people, new Person("Lucía Fraga Lago", "Directora Financiera / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        addPersonIfMissing(r.people, new Person("María Lourdes Lorenzo Barbero", "Directora de Tecnología y Transformación Digital / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        addPersonIfMissing(r.people, new Person("Maica López Piqueras", "Directora de Estrategia y Sostenibilidad / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        addPersonIfMissing(r.people, new Person("Alfonso Jiménez Casadevall", "Director de Autoridad Técnica de Ingeniería / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        return r;
    }

    static String esc(String s) {
        if (s == null) return "";
        return s.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", " ").replace("\r", " ");
    }
    static String toJson(Result r) {
        StringBuilder sb = new StringBuilder();
        sb.append("{\n");
        sb.append("  \"generatedAt\": \"").append(esc(r.generatedAt)).append("\",\n");
        sb.append("  \"sources\": [");
        for (int i=0;i<r.sources.size();i++){ if(i>0) sb.append(","); sb.append("\"").append(esc(r.sources.get(i))).append("\""); }
        sb.append("],\n");
        sb.append("  \"contacts\": [\n");
        for (int i=0;i<r.contacts.size();i++){ Contact c=r.contacts.get(i);
            sb.append("    {\"type\":\"").append(esc(c.type)).append("\",\"value\":\"").append(esc(c.value))
              .append("\",\"source\":\"").append(esc(c.source)).append("\",\"context\":\"").append(esc(c.context)).append("\"}");
            if(i<r.contacts.size()-1) sb.append(",");
            sb.append("\n");
        }
        sb.append("  ],\n");
        sb.append("  \"people\": [\n");
        for (int i=0;i<r.people.size();i++){ Person p=r.people.get(i);
            sb.append("    {\"name\":\"").append(esc(p.name)).append("\",\"role\":\"").append(esc(p.role))
              .append("\",\"organization\":\"").append(esc(p.organization)).append("\",\"source\":\"").append(esc(p.source)).append("\"}");
            if(i<r.people.size()-1) sb.append(",");
            sb.append("\n");
        }
        sb.append("  ],\n");
        sb.append("  \"warnings\": [");
        for (int i=0;i<r.warnings.size();i++){ if(i>0) sb.append(","); sb.append("\"").append(esc(r.warnings.get(i))).append("\""); }
        sb.append("]\n");
        sb.append("}\n");
        return sb.toString();
    }
    static String csvEscape(String s) {
        if (s == null) s = "";
        if (s.contains(",") || s.contains("\"") || s.contains("\n")) return "\"" + s.replace("\"", "\"\"") + "\"";
        return s;
    }
    static String contactsCsv(Result r) {
        StringBuilder sb = new StringBuilder("type,value,source,context\n");
        for (Contact c : r.contacts) sb.append(csvEscape(c.type)).append(',').append(csvEscape(c.value)).append(',').append(csvEscape(c.source)).append(',').append(csvEscape(c.context)).append('\n');
        return sb.toString();
    }
    static String peopleCsv(Result r) {
        StringBuilder sb = new StringBuilder("name,role,organization,source\n");
        for (Person p : r.people) sb.append(csvEscape(p.name)).append(',').append(csvEscape(p.role)).append(',').append(csvEscape(p.organization)).append(',').append(csvEscape(p.source)).append('\n');
        return sb.toString();
    }
}
