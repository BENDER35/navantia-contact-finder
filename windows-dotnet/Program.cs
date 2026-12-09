using System.Net;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace NavantiaScraper;

record Contact(string Type, string Value, string Source, string Context);
record Person(string Name, string Role, string Organization, string Source);

class Result
{
    public string GeneratedAt { get; set; } = DateTime.UtcNow.ToString("o");
    public List<string> Sources { get; set; } = new();
    public List<Contact> Contacts { get; set; } = new();
    public List<Person> People { get; set; } = new();
    public List<string> Warnings { get; set; } = new();
}

class Program
{
    static readonly string UA = "NavantiaContactScraper/1.0 (+https://github.com/navantia-contact-scraper; contact: local-script)";
    static readonly string[] DefaultUrls = new[]
    {
        "https://www.navantia.es/es/",
        "https://www.navantia.es/es/quienes-somos/presencia-global/",
        "https://www.navantia.es/es/quienes-somos/organigrama/"
    };

    static async Task<int> Main(string[] args)
    {
        string outDir = "output";
        var urls = new List<string>();
        bool offline = false;
        for (int i = 0; i < args.Length; i++)
        {
            switch (args[i])
            {
                case "--out":
                case "-o":
                    if (i + 1 < args.Length) outDir = args[++i];
                    break;
                case "--url":
                    if (i + 1 < args.Length) urls.Add(args[++i]);
                    break;
                case "--offline":
                    offline = true;
                    break;
                case "--help":
                case "-h":
                    Console.WriteLine("Usage: NavantiaScraper [--out DIR] [--url URL ...] [--offline]");
                    Console.WriteLine("  --out DIR    Output directory (default: output)");
                    Console.WriteLine("  --url URL    Add a source URL (can be repeated). Defaults to official Navantia pages.");
                    Console.WriteLine("  --offline    Do not fetch; use built-in reference data extracted from public pages.");
                    return 0;
                default:
                    Console.Error.WriteLine($"Unknown argument: {args[i]}");
                    break;
            }
        }
        if (urls.Count == 0) urls.AddRange(DefaultUrls);
        Directory.CreateDirectory(outDir);

        Result result = offline ? BuiltIn() : await ScrapeAsync(urls);
        Dedupe(result);

        var jsonPath = Path.Combine(outDir, "navantia_contacts.json");
        var csvContacts = Path.Combine(outDir, "navantia_contacts.csv");
        var csvPeople = Path.Combine(outDir, "navantia_people.csv");
        var opts = new JsonSerializerOptions { WriteIndented = true, PropertyNamingPolicy = JsonNamingPolicy.CamelCase, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping };
        await File.WriteAllTextAsync(jsonPath, JsonSerializer.Serialize(result, opts), new UTF8Encoding(false));
        await File.WriteAllTextAsync(csvContacts, ContactsCsv(result), new UTF8Encoding(false));
        await File.WriteAllTextAsync(csvPeople, PeopleCsv(result), new UTF8Encoding(false));

        Console.WriteLine("Navantia contact scrape complete.");
        Console.WriteLine($"Sources: {result.Sources.Count} | Contacts: {result.Contacts.Count} | People: {result.People.Count}");
        Console.WriteLine($"JSON: {Path.GetFullPath(jsonPath)}");
        Console.WriteLine($"CSV (contacts): {Path.GetFullPath(csvContacts)}");
        Console.WriteLine($"CSV (people): {Path.GetFullPath(csvPeople)}");
        if (result.Warnings.Count > 0)
        {
            Console.WriteLine("Warnings:");
            foreach (var w in result.Warnings) Console.WriteLine($" - {w}");
        }
        return 0;
    }

    static async Task<Result> ScrapeAsync(List<string> urls)
    {
        var r = new Result();
        using var handler = new HttpClientHandler { AllowAutoRedirect = true, AutomaticDecompression = DecompressionMethods.All };
        using var client = new HttpClient(handler) { Timeout = TimeSpan.FromSeconds(30) };
        client.DefaultRequestHeaders.UserAgent.ParseAdd(UA);
        client.DefaultRequestHeaders.Accept.ParseAdd("text/html,application/xhtml+xml");
        foreach (var url in urls)
        {
            r.Sources.Add(url);
            try
            {
                var resp = await client.GetAsync(url);
                if (resp.IsSuccessStatusCode)
                {
                    var html = await resp.Content.ReadAsStringAsync();
                    ExtractFromHtml(url, html, r);
                }
                else
                {
                    r.Warnings.Add($"HTTP {(int)resp.StatusCode} for {url}");
                }
            }
            catch (Exception ex)
            {
                r.Warnings.Add($"Failed to fetch {url}: {ex.GetType().Name} - {ex.Message}");
            }
        }
        MergeBaseline(r);
        return r;
    }

    static void ExtractFromHtml(string url, string html, Result r)
    {
        var text = HtmlToText(html);
        foreach (Match m in Regex.Matches(html + " " + text, @"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"))
        {
            var email = CleanEmail(m.Value);
            if (IsJunkEmail(email)) continue;
            r.Contacts.Add(new Contact("email", email.ToLowerInvariant(), url, ContextAround(text, email)));
        }
        foreach (Match m in Regex.Matches(html, @"mailto:([^""'?>\s]+)", RegexOptions.IgnoreCase))
        {
            var email = CleanEmail(WebUtility.UrlDecode(m.Groups[1].Value));
            if (!IsJunkEmail(email)) r.Contacts.Add(new Contact("email", email.ToLowerInvariant(), url, "mailto link"));
        }
        foreach (Match m in Regex.Matches(text, @"(?:(?:\+34|0034)[\s.\-]?)?(?:\d[\s.\-]?){8,11}"))
        {
            var raw = m.Value.Trim();
            var digits = Regex.Replace(raw, @"[^0-9+]", "");
            var norm = NormalizePhone(digits);
            if (norm == null) continue;
            var ctx = ContextAround(text, raw);
            if (ctx.ToLowerInvariant().Contains("cookie")) continue;
            r.Contacts.Add(new Contact("phone", norm, url, ctx));
        }
        foreach (var line in text.Split('\n'))
        {
            var l = line.Trim();
            if (l.Length < 6 || l.Length > 180) continue;
            var ll = l.ToLowerInvariant();
            bool addr = (ll.Contains("madrid") || ll.Contains("cartagena") || ll.Contains("ferrol") || ll.Contains("cádiz") || ll.Contains("cadiz") || ll.Contains("san fernando") || ll.Contains("puerto real") || ll.Contains("ría de ferrol") || ll.Contains("ria de ferrol") || ll.Contains("fene") || ll.Contains("sede") || ll.Contains("astillero") || ll.Contains("oficina"))
                && (ll.Contains("calle") || ll.Contains("avda") || ll.Contains("avenida") || ll.Contains("paseo") || ll.Contains("plaza") || ll.Contains("polígono") || ll.Contains("poligono") || ll.Contains("c/") || ll.Contains("sede") || ll.Contains("astillero") || ll.Contains("oficina") || ll.Contains("madrid") || ll.Contains("cartagena") || ll.Contains("ferrol") || ll.Contains("cádiz") || ll.Contains("cadiz"));
            if (addr) r.Contacts.Add(new Contact("location", l, url, "location text"));
        }
        ExtractPeople(url, text, r);
        foreach (Match m in Regex.Matches(html, @"https?://(?:www\.)?(?:linkedin\.com/company/navantia|x\.com/navantiaoficial|twitter\.com/navantiaoficial|www\.instagram\.com/navantia_oficial/|www\.facebook\.com/navantiaoficial|www\.youtube\.com/(?:c/|@)?navantiaoficial)[^""'\s<]*", RegexOptions.IgnoreCase))
        {
            r.Contacts.Add(new Contact("web", WebUtility.HtmlDecode(m.Value).Replace("&amp;", "&"), url, "social/profile link"));
        }
    }

    static void ExtractPeople(string url, string text, Result r)
    {
        var lines = text.Split('\n');
        var nameLike = new Regex(@"^(?:D\.?|Dña\.?|Dª\.?|Don|Doña|Sr\.?|Sra\.?)\s+[A-ZÁÉÍÓÚÑ][^0-9]{4,80}$");
        var roleHint = new Regex(@"(?i)(presidente|director|directora|secretario|secretaria|vicepresidente|consejero|vocal|jefe|gerente|responsable|comité|consejo)");
        for (int i = 0; i < lines.Length; i++)
        {
            var l = lines[i].Trim();
            if (l.Length < 5 || l.Length > 120) continue;
            if (nameLike.IsMatch(l))
            {
                string role = "";
                for (int j = Math.Max(0, i - 2); j <= Math.Min(lines.Length - 1, i + 2); j++)
                {
                    if (j == i) continue;
                    var cand = lines[j].Trim();
                    if (roleHint.IsMatch(cand) && cand.Length < 120 && !nameLike.IsMatch(cand)) { role = cand; break; }
                }
                if (!string.IsNullOrEmpty(role)) r.People.Add(new Person(CleanName(l), role, "Navantia", url));
            }
        }
        var pres = Regex.Match(text, @"Presidente\s+(?:Sr\.\s+)?(D\.?\s*[A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñ\s]+?)\s+PRESIDENTE", RegexOptions.Singleline);
        if (pres.Success) r.People.Add(new Person(CleanName(pres.Groups[1].Value.Trim()), "Presidente (Chairman)", "Navantia S.A., S.M.E.", url));
    }

    static string CleanName(string n) => Regex.Replace(n, @"\s+", " ").Replace("Sr. ", "").Replace("Sr ", "").Trim();
    static void MergeBaseline(Result r)
    {
        AddIfMissing(r.Contacts, new Contact("phone", "+34 913 35 84 00", "https://www.navantia.es/ (public footer)", "NAVANTIA CONTACTO (Sede central / general)"));
        AddIfMissing(r.Contacts, new Contact("phone", "+34 981 35 20 40", "https://www.navantia.es/ (public footer)", "REPARACIONES CONTACTO"));
        AddIfMissing(r.Contacts, new Contact("location", "Sede Central Navantia - Madrid, Spain (ver presencia global)", "https://www.navantia.es/es/quienes-somos/presencia-global/", "Public location reference"));
        AddIfMissing(r.Contacts, new Contact("location", "Astillero / Reparaciones - Ría de Ferrol (Ferrol), Spain", "https://www.navantia.es/es/quienes-somos/presencia-global/", "Public location reference"));
        AddIfMissing(r.Contacts, new Contact("location", "Astillero - Bahía de Cádiz (San Fernando / Puerto Real / Cádiz), Spain", "https://www.navantia.es/es/quienes-somos/presencia-global/", "Public location reference"));
        AddIfMissing(r.Contacts, new Contact("location", "Astillero - Cartagena (Murcia), Spain", "https://www.navantia.es/es/quienes-somos/presencia-global/", "Public location reference"));
        AddIfMissing(r.Contacts, new Contact("web", "https://www.navantia.es/", "https://www.navantia.es/", "Official website"));
        AddIfMissing(r.Contacts, new Contact("web", "https://www.linkedin.com/company/navantia", "https://www.navantia.es/ (public footer)", "LinkedIn"));

        AddPersonIfMissing(r.People, new Person("Ricardo Domínguez García-Baquero", "Presidente (Chairman)", "Navantia S.A., S.M.E.", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Donato Martínez Pérez de Rojas", "Director de Operaciones y Negocios / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Javier Herrador del Río", "Director de Navantia Seanergies / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("José Luis Caramés Lage", "Director de Asesoría Jurídica / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("María del Carmen López Calderón", "Directora de Auditoría Interna / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("José Manuel Mondéjar Gómez", "Director de Servicios Corporativos / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("David Nieto Míguez", "Director de Negocio de Reparaciones / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Francisco Javier Romero Caramelo", "Director de Negocio de Sistemas y Servicios / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Alberto Cervantes Yuste", "Director de Negocio de Construcción Naval / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Bárbara Fernández García", "Directora de Recursos Humanos / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Abel Méndez Díaz", "Director de Secretaría del Consejo y Cumplimiento / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("José Luis Fernández Martín", "Director de Compras / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Jorge Filgueira Díaz", "Director de Sistemas y Tecnologías de la Información y Comunicaciones / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Rafael Suárez Castaño", "Director de Comunicación y Relaciones Institucionales / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Lucía Fraga Lago", "Directora Financiera / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("María Lourdes Lorenzo Barbero", "Directora de Tecnología y Transformación Digital / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Maica López Piqueras", "Directora de Estrategia y Sostenibilidad / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Alfonso Jiménez Casadevall", "Director de Autoridad Técnica de Ingeniería / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
    }
    static void AddIfMissing(List<Contact> list, Contact c) { if (!list.Any(x => x.Type == c.Type && x.Value.Equals(c.Value, StringComparison.OrdinalIgnoreCase))) list.Add(c); }
    static void AddPersonIfMissing(List<Person> list, Person p) { if (!list.Any(x => x.Name.Equals(p.Name, StringComparison.OrdinalIgnoreCase) && x.Role.Equals(p.Role, StringComparison.OrdinalIgnoreCase))) list.Add(p); }

    static string? NormalizePhone(string digits)
    {
        var d = Regex.Replace(digits, @"[^0-9]", "");
        if (d.StartsWith("0034")) d = d[2..];
        if (d.StartsWith("34") && d.Length == 11) d = d[2..];
        if (d.Length == 9) return $"+34 {d[..3]} {d.Substring(3,2)} {d.Substring(5,2)} {d.Substring(7,2)}";
        if (d.Length == 11 && digits.StartsWith("+34")) return $"+34 {d.Substring(2,3)} {d.Substring(5,2)} {d.Substring(7,2)} {d.Substring(9,2)}";
        return null;
    }
    static string CleanEmail(string e) => Regex.Replace(Regex.Replace(e.Trim().Replace("mailto:", ""), @"[\\>\""') ,;]+$", ""), @"^[<\""'(]+", "");
    static bool IsJunkEmail(string e) { var l = e.ToLowerInvariant(); if (!l.Contains('@') || !l.Contains('.')) return true; if (l.EndsWith(".png") || l.EndsWith(".jpg") || l.EndsWith(".webp")) return true; if (l.Contains("example.com") || l.Contains("sentry") || l.Contains("wix")) return true; return false; }
    static string ContextAround(string text, string needle)
    {
        var idx = text.IndexOf(needle, StringComparison.OrdinalIgnoreCase);
        if (idx < 0) return "";
        var start = Math.Max(0, idx - 50);
        var end = Math.Min(text.Length, idx + needle.Length + 60);
        return Regex.Replace(text[start..end], @"\s+", " ").Trim();
    }
    static string HtmlToText(string html)
    {
        var s = html;
        s = Regex.Replace(s, @"(?is)<script.*?>.*?</script>", " ");
        s = Regex.Replace(s, @"(?is)<style.*?>.*?</style>", " ");
        s = Regex.Replace(s, @"(?is)<noscript.*?>.*?</noscript>", " ");
        s = Regex.Replace(s, @"(?i)<br\s*/?>", "\n");
        s = Regex.Replace(s, @"(?i)</(p|div|li|tr|h1|h2|h3|h4|h5|h6|td|th|section|article)>", "\n");
        s = Regex.Replace(s, @"(?is)<[^>]+>", " ");
        s = WebUtility.HtmlDecode(s).Replace('\u00A0', ' ');
        var sb = new StringBuilder();
        foreach (var line in s.Split(new[] { "\r\n", "\n", "\r" }, StringSplitOptions.None))
        {
            var l = Regex.Replace(line, @"\s+", " ").Trim();
            if (l.Length > 0) sb.AppendLine(l);
        }
        return sb.ToString();
    }

    static void Dedupe(Result r)
    {
        r.Contacts = r.Contacts.GroupBy(c => (c.Type + "|" + c.Value).ToLowerInvariant()).Select(g => g.First()).ToList();
        r.People = r.People.GroupBy(p => (p.Name + "|" + p.Role).ToLowerInvariant()).Select(g => g.First()).ToList();
    }

    static Result BuiltIn()
    {
        var r = new Result();
        r.Sources.AddRange(DefaultUrls);
        r.Warnings.Add("Offline mode: using built-in reference data extracted from public Navantia pages.");
        MergeBaseline(r);
        AddPersonIfMissing(r.People, new Person("José Luis Caramés Lage", "Director de Asesoría Jurídica / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("María del Carmen López Calderón", "Directora de Auditoría Interna / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("José Manuel Mondéjar Gómez", "Director de Servicios Corporativos / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("David Nieto Míguez", "Director de Negocio de Reparaciones / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Francisco Javier Romero Caramelo", "Director de Negocio de Sistemas y Servicios / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Alberto Cervantes Yuste", "Director de Negocio de Construcción Naval / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Bárbara Fernández García", "Directora de Recursos Humanos / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Abel Méndez Díaz", "Director de Secretaría del Consejo y Cumplimiento / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("José Luis Fernández Martín", "Director de Compras / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Jorge Filgueira Díaz", "Director de Sistemas y Tecnologías de la Información y Comunicaciones / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Rafael Suárez Castaño", "Director de Comunicación y Relaciones Institucionales / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Lucía Fraga Lago", "Directora Financiera / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("María Lourdes Lorenzo Barbero", "Directora de Tecnología y Transformación Digital / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Maica López Piqueras", "Directora de Estrategia y Sostenibilidad / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        AddPersonIfMissing(r.People, new Person("Alfonso Jiménez Casadevall", "Director de Autoridad Técnica de Ingeniería / Miembro Comité de Dirección", "Navantia", "https://www.navantia.es/es/quienes-somos/organigrama/"));
        return r;
    }

    static string CsvEscape(string? s)
    {
        s ??= "";
        if (s.Contains(',') || s.Contains('"') || s.Contains('\n')) return "\"" + s.Replace("\"", "\"\"") + "\"";
        return s;
    }
    static string ContactsCsv(Result r)
    {
        var sb = new StringBuilder("type,value,source,context\n");
        foreach (var c in r.Contacts) sb.AppendLine($"{CsvEscape(c.Type)},{CsvEscape(c.Value)},{CsvEscape(c.Source)},{CsvEscape(c.Context)}");
        return sb.ToString();
    }
    static string PeopleCsv(Result r)
    {
        var sb = new StringBuilder("name,role,organization,source\n");
        foreach (var p in r.People) sb.AppendLine($"{CsvEscape(p.Name)},{CsvEscape(p.Role)},{CsvEscape(p.Organization)},{CsvEscape(p.Source)}");
        return sb.ToString();
    }
}
