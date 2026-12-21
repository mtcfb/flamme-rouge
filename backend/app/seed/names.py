"""Fictional teams and riders for the demo. Any likeness to real riders is chance. Some names carry
accents on purpose: the start list, the database and the pages must keep them."""

TEAMS = (
    "Kaçkar Mountain Club",
    "Aegean Velo",
    "Bosphorus Pro Cycling",
    "Anatolian Wolves",
    "Lykia Racing",
    "Ararat Cycling Team",
    "Toros Express",
    "Göreme Riders",
)

# (name, nationality, birth date); six per team, in team order.
RIDERS = (
    ("Emre Kaçar", "TUR", "1997-03-14"),
    ("Luca Bertolini", "ITA", "1995-07-02"),
    ("Jonas Weißmann", "GER", "2003-01-21"),
    ("Mateo Ruiz Peña", "ESP", "1999-11-08"),
    ("Pieter de Vries", "NED", "1994-05-30"),
    ("Ahmet Yılmaz", "TUR", "2004-02-17"),
    ("Théo Lefèvre", "FRA", "1998-09-12"),
    ("Nikolaos Papadakis", "GRE", "1996-04-25"),
    ("Søren Kjærgaard", "DEN", "2002-08-03"),
    ("Oğuz Demirtaş", "TUR", "1993-12-19"),
    ("Andrés Gómez", "COL", "2001-06-07"),
    ("Tomasz Wiśniewski", "POL", "1997-10-29"),
    ("Burak Şahin", "TUR", "1995-01-11"),
    ("Kasper Lindqvist", "SWE", "2003-07-16"),
    ("Joaquín Álvarez", "ESP", "1996-03-04"),
    ("Julien Rousseau", "FRA", "1999-05-22"),
    ("Ivan Petrović", "SRB", "1994-09-09"),
    ("Can Özdemir", "TUR", "2005-04-01"),
    ("Arnaud Château", "BEL", "1998-02-27"),
    ("Lars Øvrebø", "NOR", "2000-12-05"),
    ("Kerem Aksoy", "TUR", "1997-06-18"),
    ("Giorgio Mancini", "ITA", "1993-08-14"),
    ("Mikel Etxeberria", "ESP", "2002-10-10"),
    ("Dávid Horváth", "HUN", "1996-11-23"),
    ("Yusuf Çelik", "TUR", "1998-04-06"),
    ("Rémi Dubois", "FRA", "2004-09-28"),
    ("Jakub Novák", "CZE", "1995-02-13"),
    ("Hakan Erdoğan", "TUR", "1994-07-31"),
    ("Felipe Araújo", "POR", "2001-03-19"),
    ("Mathis Kühn", "GER", "1999-12-02"),
    ("Serkan Doğru", "TUR", "1996-05-15"),
    ("Elias Bäckström", "FIN", "2003-11-27"),
    ("Valentin Popescu", "ROU", "1997-01-08"),
    ("Nicolás Ibáñez", "ARG", "1995-10-20"),
    ("Murat Güneş", "TUR", "2000-06-24"),
    ("Simon Østergaard", "DEN", "1998-08-11"),
    ("Baran Koç", "TUR", "2005-01-30"),
    ("Alessandro Riva", "ITA", "1994-03-22"),
    ("Grégoire Morel", "FRA", "1996-07-07"),
    ("Tobias Schäfer", "GER", "2002-05-05"),
    ("Kaan Arslan", "TUR", "1999-09-16"),
    ("Žan Kovačič", "SLO", "1997-12-12"),
    ("Deniz Türkmen", "TUR", "1995-04-03"),
    ("Hugo Marchand", "FRA", "2003-02-09"),
    ("Rui Gonçalves", "POR", "1998-11-01"),
    ("Erik Sjöberg", "SWE", "1996-06-26"),
    ("Volkan Ateş", "TUR", "1993-10-14"),
    ("Pablo Muñoz", "ESP", "2001-08-21"),
)


def start_list(first_bib: int = 1, teams: int = 8, per_team: int = 6) -> str:
    """The pasted start list: bib, name, nationality, birth date, team. Bibs by team: 1–6, 11–16…"""
    lines = []
    for t in range(teams):
        for r in range(per_team):
            name, nat, born = RIDERS[(t * per_team + r) % len(RIDERS)]
            bib = first_bib + t * 10 + r
            lines.append(f"{bib}, {name}, {nat}, {born}, {TEAMS[t]}")
    return "\n".join(lines)
