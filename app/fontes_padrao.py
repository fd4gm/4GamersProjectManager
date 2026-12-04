"""Initial editable sources. Seeding runs once; removals are respected afterwards."""
FONTES = [
    ('TechPowerUp','https://www.techpowerup.com/rss/news','hardware'),
    ('VideoCardz','https://videocardz.com/rss-feed','hardware'),
    ("Tom’s Hardware",'https://www.tomshardware.com/feeds.xml','hardware'),
    ('NVIDIA','https://nvidianews.nvidia.com/releases.xml','hardware'),
    ('AMD','https://ir.amd.com/news-events/press-releases/rss','hardware'),
    ('Intel','https://www.intc.com/news-events/press-releases/rss','hardware'),
    ('Google Trends BR','https://trends.google.com/trending/rss?geo=BR','tendencias'),
    ('Hugo Gloss','https://hugogloss.uol.com.br/feed','cultura'),
    ('UOL Economia','https://rss.uol.com.br/feed/economia.xml','economia'),
    ('UOL Esporte','https://rss.uol.com.br/feed/esporte.xml','esporte'),
    ('Folha · Em cima da hora','https://feeds.folha.uol.com.br/emcimadahora/rss091.xml','noticias'),
    ('G1 Pop & Arte','https://g1.globo.com/rss/g1/pop-arte/','cultura'),
]

def completar(config):
    urls={f['url'] for f in config.get('fontes',[])}
    config.setdefault('fontes',[]).extend({'nome':n,'url':u,'tipo':'rss','nota':5,'tags':[t],'ativo':True} for n,u,t in FONTES if u not in urls)
    config.update(fontes_padrao_versao=1)
    config.setdefault('tiktok',True)
    config.setdefault('pecas_por_coleta',0)
    config.setdefault('nota_minima',6)
    return config
