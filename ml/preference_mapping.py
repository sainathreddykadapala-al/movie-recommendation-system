"""
CineMatch AI - Transparent Preference, Genre, Mood & Intent Mapping Dictionary
------------------------------------------------------------------------------
Editable, rule-transparent natural-language understanding module for Mode B
("Find Movies Based on Your Preferences").

Kept strictly separate from the existing title-similarity model in ml/recommendation.py.
"""

import re

# ---------------------------------------------------------------------------
# Configurable & Documented Relevance Score Weights (Must sum to 1.0)
# Note: Represents content-matching relevance, NOT model accuracy or probability.
# ---------------------------------------------------------------------------
PREFERENCE_SCORE_WEIGHTS = {
    'textual_similarity': 0.30,  # Cosine similarity via existing fitted TF-IDF vectorizer
    'genre_match': 0.35,         # Alignment with extracted primary & secondary genres
    'keyword_match': 0.15,       # Direct match of extracted content keywords/subgenres
    'theme_mood_match': 0.10,    # Match against expanded mood & thematic concepts
    'language_industry': 0.10,   # Bonus/match for language or industry preference
}

# Genre canonicalization aliases (dataset uses 'Science Fiction', registry uses 'Sci-Fi')
GENRE_ALIASES = {
    'sci-fi': 'Sci-Fi',
    'scifi': 'Sci-Fi',
    'sci fi': 'Sci-Fi',
    'science fiction': 'Sci-Fi',
    'sciencefiction': 'Sci-Fi',
    'romantic': 'Romance',
    'animated': 'Animation',
    'cartoon': 'Animation',
    'kids': 'Family',
    'children': 'Family',
    'suspense': 'Thriller',
    'detective': 'Mystery',
    'biopic': 'Biography',
}

# Canonical genre -> TMDB genre ID mapping (for optional TMDB discover supplement)
CANONICAL_GENRE_TO_TMDB_ID = {
    'Action': 28,
    'Adventure': 12,
    'Animation': 16,
    'Comedy': 35,
    'Crime': 80,
    'Documentary': 99,
    'Drama': 18,
    'Family': 10751,
    'Fantasy': 14,
    'History': 36,
    'Horror': 27,
    'Music': 10402,
    'Mystery': 9648,
    'Romance': 10749,
    'Sci-Fi': 878,
    'Thriller': 53,
    'War': 10752,
    'Western': 37,
}

# ---------------------------------------------------------------------------
# Phrase-level Intent Dictionary (checked longest-match-first)
# Maps natural-language phrases to primary genres, related genres, moods, and
# expanded TF-IDF / keyword terms.
# ---------------------------------------------------------------------------
INTENT_PHRASE_MAPPINGS = {
    'family entertainer': {
        'primary_genres': ['Family', 'Comedy'],
        'secondary_genres': ['Animation', 'Adventure'],
        'moods': ['feel-good', 'cheerful', 'wholesome', 'lighthearted'],
        'themes': ['family-friendly', 'family', 'humor', 'bonding', 'fun', 'celebration', 'children', 'laughter'],
        'tfidf_terms': ['family', 'comedy', 'adventure', 'animation', 'fun', 'children', 'heartwarming', 'laugh'],
    },
    'family entertainment': {
        'primary_genres': ['Family', 'Comedy'],
        'secondary_genres': ['Animation', 'Adventure'],
        'moods': ['feel-good', 'cheerful', 'wholesome'],
        'themes': ['family-friendly', 'family', 'fun', 'bonding', 'children'],
        'tfidf_terms': ['family', 'comedy', 'adventure', 'animation', 'fun', 'heartwarming'],
    },
    'family drama': {
        'primary_genres': ['Drama', 'Family'],
        'secondary_genres': ['Romance'],
        'moods': ['emotional', 'heartfelt', 'touching'],
        'themes': ['family relationships', 'parenting', 'bonding', 'life events', 'sacrifice', 'home'],
        'tfidf_terms': ['family', 'drama', 'emotional', 'father', 'mother', 'son', 'daughter', 'relationship', 'life'],
    },
    'emotional family drama': {
        'primary_genres': ['Drama', 'Family'],
        'secondary_genres': [],
        'moods': ['emotional', 'heartfelt', 'moving', 'poignant'],
        'themes': ['family relationships', 'emotional story', 'life struggles', 'bonding', 'sacrifice'],
        'tfidf_terms': ['family', 'drama', 'emotional', 'love', 'father', 'mother', 'life', 'heartwarming'],
    },
    'romantic comedy': {
        'primary_genres': ['Romance', 'Comedy'],
        'secondary_genres': [],
        'moods': ['romantic', 'lighthearted', 'charming', 'playful'],
        'themes': ['love', 'relationships', 'dating', 'marriage', 'humor', 'couple'],
        'tfidf_terms': ['romance', 'comedy', 'love', 'relationship', 'couple', 'wedding', 'funny', 'dating'],
    },
    'rom com': {
        'primary_genres': ['Romance', 'Comedy'],
        'secondary_genres': [],
        'moods': ['romantic', 'lighthearted', 'playful'],
        'themes': ['love', 'relationships', 'dating', 'humor'],
        'tfidf_terms': ['romance', 'comedy', 'love', 'relationship', 'couple', 'funny'],
    },
    'rom-com': {
        'primary_genres': ['Romance', 'Comedy'],
        'secondary_genres': [],
        'moods': ['romantic', 'lighthearted', 'playful'],
        'themes': ['love', 'relationships', 'dating', 'humor'],
        'tfidf_terms': ['romance', 'comedy', 'love', 'relationship', 'couple', 'funny'],
    },
    'unexpected twists': {
        'primary_genres': ['Thriller', 'Mystery'],
        'secondary_genres': ['Crime', 'Drama'],
        'moods': ['suspenseful', 'mind-bending', 'tense'],
        'themes': ['plot twist', 'suspense', 'investigation', 'psychological', 'secret', 'conspiracy'],
        'tfidf_terms': ['thriller', 'mystery', 'twist', 'suspense', 'secret', 'detective', 'psychological', 'murder'],
    },
    'plot twist': {
        'primary_genres': ['Thriller', 'Mystery'],
        'secondary_genres': ['Crime'],
        'moods': ['suspenseful', 'mind-bending'],
        'themes': ['plot twist', 'suspense', 'deception', 'mystery'],
        'tfidf_terms': ['thriller', 'mystery', 'twist', 'suspense', 'psychological'],
    },
    'suitable for children': {
        'primary_genres': ['Animation', 'Family'],
        'secondary_genres': ['Adventure', 'Comedy'],
        'moods': ['wholesome', 'cheerful', 'magical'],
        'themes': ['children', 'kids', 'family-friendly', 'friendship', 'magic'],
        'tfidf_terms': ['animation', 'family', 'children', 'kids', 'adventure', 'friendship', 'magic'],
    },
    'science fiction': {
        'primary_genres': ['Sci-Fi'],
        'secondary_genres': ['Adventure', 'Action'],
        'moods': ['futuristic', 'imaginative', 'awe-inspiring'],
        'themes': ['space', 'futuristic technology', 'artificial intelligence', 'aliens', 'time travel'],
        'tfidf_terms': ['sciencefiction', 'science', 'fiction', 'space', 'future', 'alien', 'technology', 'robot', 'planet'],
    },
    'sci-fi': {
        'primary_genres': ['Sci-Fi'],
        'secondary_genres': ['Adventure', 'Action'],
        'moods': ['futuristic', 'imaginative'],
        'themes': ['space', 'futuristic technology', 'artificial intelligence', 'aliens'],
        'tfidf_terms': ['sciencefiction', 'science', 'fiction', 'space', 'future', 'alien', 'technology'],
    },
    'sci fi': {
        'primary_genres': ['Sci-Fi'],
        'secondary_genres': ['Adventure', 'Action'],
        'moods': ['futuristic', 'imaginative'],
        'themes': ['space', 'futuristic technology', 'artificial intelligence', 'aliens'],
        'tfidf_terms': ['sciencefiction', 'science', 'fiction', 'space', 'future', 'alien', 'technology'],
    },
    'feel good': {
        'primary_genres': ['Comedy', 'Family'],
        'secondary_genres': ['Drama', 'Romance'],
        'moods': ['uplifting', 'cheerful', 'warm'],
        'themes': ['friendship', 'hope', 'joy', 'inspiration', 'kindness'],
        'tfidf_terms': ['comedy', 'family', 'friendship', 'happy', 'heartwarming', 'dream', 'hope'],
    },
    'feel-good': {
        'primary_genres': ['Comedy', 'Family'],
        'secondary_genres': ['Drama', 'Romance'],
        'moods': ['uplifting', 'cheerful', 'warm'],
        'themes': ['friendship', 'hope', 'joy', 'inspiration'],
        'tfidf_terms': ['comedy', 'family', 'friendship', 'happy', 'heartwarming', 'hope'],
    },
    'horror night': {
        'primary_genres': ['Horror'],
        'secondary_genres': ['Thriller', 'Mystery'],
        'moods': ['scary', 'dark', 'suspenseful'],
        'themes': ['supernatural', 'ghosts', 'haunted', 'monsters', 'paranormal'],
        'tfidf_terms': ['horror', 'ghost', 'haunted', 'supernatural', 'evil', 'demon', 'terror', 'nightmare'],
    },
    'martial arts': {
        'primary_genres': ['Action'],
        'secondary_genres': ['Adventure', 'Drama'],
        'moods': ['intense', 'adrenaline'],
        'themes': ['martial arts', 'combat', 'fighting', 'honor'],
        'tfidf_terms': ['action', 'martial', 'kung', 'fight', 'warrior', 'combat'],
    },
    'love story': {
        'primary_genres': ['Romance'],
        'secondary_genres': ['Drama'],
        'moods': ['romantic', 'emotional'],
        'themes': ['love', 'relationships', 'heartbreak', 'devotion'],
        'tfidf_terms': ['romance', 'love', 'relationship', 'heart', 'couple'],
    },
    'time travel': {
        'primary_genres': ['Sci-Fi'],
        'secondary_genres': ['Adventure', 'Thriller'],
        'moods': ['mind-bending', 'futuristic'],
        'themes': ['time travel', 'future', 'paradox', 'science'],
        'tfidf_terms': ['sciencefiction', 'time', 'travel', 'future', 'past', 'timeline'],
    },
    'artificial intelligence': {
        'primary_genres': ['Sci-Fi'],
        'secondary_genres': ['Thriller', 'Drama'],
        'moods': ['futuristic', 'thought-provoking'],
        'themes': ['artificial intelligence', 'robot', 'technology', 'android'],
        'tfidf_terms': ['sciencefiction', 'robot', 'android', 'computer', 'technology', 'future'],
    },
}

# ---------------------------------------------------------------------------
# Single-Word Genre, Subgenre, Mood & Theme Synonym Dictionary
# ---------------------------------------------------------------------------
KEYWORD_INTENT_MAP = {
    # Family & Animation
    'family': {
        'genres': ['Family'],
        'secondary_genres': ['Comedy', 'Animation'],
        'themes': ['family-friendly', 'family relationships', 'bonding'],
        'tfidf_terms': ['family', 'home', 'children', 'parent'],
    },
    'entertainer': {
        'genres': ['Comedy', 'Family'],
        'secondary_genres': ['Action', 'Adventure'],
        'themes': ['fun', 'entertaining', 'crowd-pleaser'],
        'tfidf_terms': ['comedy', 'fun', 'adventure', 'music', 'laugh'],
    },
    'children': {
        'genres': ['Family', 'Animation'],
        'secondary_genres': ['Adventure'],
        'themes': ['kids', 'childhood', 'family-friendly'],
        'tfidf_terms': ['children', 'kids', 'family', 'animation', 'magic'],
    },
    'kids': {
        'genres': ['Family', 'Animation'],
        'secondary_genres': ['Adventure', 'Comedy'],
        'themes': ['children', 'family-friendly'],
        'tfidf_terms': ['kids', 'children', 'family', 'animation'],
    },
    'animated': {
        'genres': ['Animation'],
        'secondary_genres': ['Family', 'Adventure'],
        'themes': ['animation', 'visual storytelling'],
        'tfidf_terms': ['animation', 'animated', 'family', 'adventure'],
    },
    'animation': {
        'genres': ['Animation'],
        'secondary_genres': ['Family', 'Adventure'],
        'themes': ['animation', 'visual storytelling'],
        'tfidf_terms': ['animation', 'family', 'adventure'],
    },
    'anime': {
        'genres': ['Animation'],
        'secondary_genres': ['Fantasy', 'Adventure', 'Action'],
        'themes': ['anime', 'japanese animation'],
        'tfidf_terms': ['animation', 'anime', 'fantasy', 'spirit', 'magic'],
    },

    # Horror & Supernatural
    'horror': {
        'genres': ['Horror'],
        'secondary_genres': ['Thriller', 'Mystery'],
        'themes': ['supernatural', 'ghosts', 'haunted places', 'monsters', 'paranormal'],
        'tfidf_terms': ['horror', 'ghost', 'haunted', 'supernatural', 'monster', 'demon', 'terror', 'scary'],
    },
    'scary': {
        'genres': ['Horror'],
        'secondary_genres': ['Thriller'],
        'themes': ['fear', 'supernatural', 'monsters'],
        'tfidf_terms': ['horror', 'scary', 'terror', 'ghost', 'haunted', 'killer'],
    },
    'spooky': {
        'genres': ['Horror', 'Mystery'],
        'secondary_genres': ['Fantasy'],
        'themes': ['ghosts', 'haunted', 'supernatural'],
        'tfidf_terms': ['horror', 'ghost', 'haunted', 'supernatural', 'dark'],
    },
    'ghost': {
        'genres': ['Horror'],
        'secondary_genres': ['Mystery', 'Thriller'],
        'themes': ['ghosts', 'haunted', 'supernatural', 'paranormal'],
        'tfidf_terms': ['horror', 'ghost', 'spirit', 'haunted', 'supernatural'],
    },
    'ghosts': {
        'genres': ['Horror'],
        'secondary_genres': ['Mystery', 'Thriller'],
        'themes': ['ghosts', 'haunted', 'supernatural', 'paranormal'],
        'tfidf_terms': ['horror', 'ghost', 'spirit', 'haunted', 'supernatural'],
    },
    'haunted': {
        'genres': ['Horror'],
        'secondary_genres': ['Mystery', 'Thriller'],
        'themes': ['haunted house', 'ghosts', 'paranormal'],
        'tfidf_terms': ['horror', 'haunted', 'house', 'ghost', 'curse'],
    },
    'supernatural': {
        'genres': ['Horror', 'Fantasy'],
        'secondary_genres': ['Thriller', 'Mystery'],
        'themes': ['supernatural', 'paranormal', 'spirits'],
        'tfidf_terms': ['supernatural', 'horror', 'ghost', 'demon', 'curse', 'magic'],
    },
    'paranormal': {
        'genres': ['Horror', 'Mystery'],
        'secondary_genres': ['Thriller'],
        'themes': ['paranormal', 'haunted', 'ghosts'],
        'tfidf_terms': ['horror', 'paranormal', 'ghost', 'haunted', 'spirit'],
    },
    'zombie': {
        'genres': ['Horror'],
        'secondary_genres': ['Action', 'Thriller'],
        'themes': ['zombie', 'outbreak', 'survival'],
        'tfidf_terms': ['horror', 'zombie', 'virus', 'infection', 'survival'],
    },

    # Romance
    'romance': {
        'genres': ['Romance'],
        'secondary_genres': ['Drama'],
        'themes': ['love', 'relationships', 'emotional connection'],
        'tfidf_terms': ['romance', 'love', 'relationship', 'couple', 'heart'],
    },
    'romantic': {
        'genres': ['Romance'],
        'secondary_genres': ['Drama', 'Comedy'],
        'themes': ['love', 'relationships', 'romantic'],
        'tfidf_terms': ['romance', 'love', 'relationship', 'couple', 'passion'],
    },
    'love': {
        'genres': ['Romance'],
        'secondary_genres': ['Drama'],
        'themes': ['love', 'relationships', 'devotion'],
        'tfidf_terms': ['romance', 'love', 'relationship', 'heart'],
    },

    # Comedy
    'comedy': {
        'genres': ['Comedy'],
        'secondary_genres': [],
        'themes': ['humor', 'funny situations', 'satire', 'laughter'],
        'tfidf_terms': ['comedy', 'funny', 'humor', 'laugh', 'hilarious', 'satire'],
    },
    'funny': {
        'genres': ['Comedy'],
        'secondary_genres': ['Family'],
        'themes': ['humor', 'funny situations'],
        'tfidf_terms': ['comedy', 'funny', 'humor', 'laugh'],
    },
    'humor': {
        'genres': ['Comedy'],
        'secondary_genres': [],
        'themes': ['humor', 'wit', 'satire'],
        'tfidf_terms': ['comedy', 'humor', 'funny', 'satire'],
    },
    'satire': {
        'genres': ['Comedy', 'Drama'],
        'secondary_genres': [],
        'themes': ['satire', 'social commentary', 'irony'],
        'tfidf_terms': ['comedy', 'satire', 'society', 'irony', 'political'],
    },
    'weekend': {
        'genres': [],
        'secondary_genres': ['Comedy', 'Adventure'],
        'themes': ['relaxing', 'entertaining', 'fun'],
        'tfidf_terms': ['fun', 'adventure', 'friend', 'party'],
    },

    # Action & Crime
    'action': {
        'genres': ['Action'],
        'secondary_genres': ['Adventure', 'Thriller'],
        'themes': ['fighting', 'chase', 'combat', 'heroism'],
        'tfidf_terms': ['action', 'fight', 'battle', 'chase', 'explosion', 'mission', 'hero'],
    },
    'fighting': {
        'genres': ['Action'],
        'secondary_genres': ['Crime', 'Drama'],
        'themes': ['fighting', 'combat', 'martial arts'],
        'tfidf_terms': ['action', 'fight', 'combat', 'warrior', 'battle'],
    },
    'espionage': {
        'genres': ['Action', 'Thriller'],
        'secondary_genres': ['Mystery'],
        'themes': ['espionage', 'spy', 'undercover', 'intelligence'],
        'tfidf_terms': ['spy', 'espionage', 'agent', 'secret', 'cia', 'mission', 'thriller'],
    },
    'spy': {
        'genres': ['Action', 'Thriller'],
        'secondary_genres': ['Adventure'],
        'themes': ['espionage', 'undercover', 'secret agent'],
        'tfidf_terms': ['spy', 'agent', 'secret', 'mission', 'espionage'],
    },
    'crime': {
        'genres': ['Crime'],
        'secondary_genres': ['Thriller', 'Drama'],
        'themes': ['crime', 'heist', 'gangster', 'underworld', 'investigation'],
        'tfidf_terms': ['crime', 'criminal', 'police', 'detective', 'gangster', 'heist', 'mafia'],
    },
    'heist': {
        'genres': ['Crime', 'Thriller'],
        'secondary_genres': ['Action'],
        'themes': ['heist', 'robbery', 'mastermind'],
        'tfidf_terms': ['heist', 'robbery', 'bank', 'thief', 'crime', 'plan'],
    },
    'superhero': {
        'genres': ['Action', 'Adventure', 'Sci-Fi'],
        'secondary_genres': ['Fantasy'],
        'themes': ['superhero', 'superpowers', 'saving the world'],
        'tfidf_terms': ['superhero', 'hero', 'power', 'villain', 'comic', 'action'],
    },

    # Thriller, Suspense & Mystery
    'thriller': {
        'genres': ['Thriller'],
        'secondary_genres': ['Mystery', 'Crime'],
        'themes': ['suspense', 'tension', 'investigation', 'psychological'],
        'tfidf_terms': ['thriller', 'suspense', 'mystery', 'murder', 'danger', 'tension'],
    },
    'suspense': {
        'genres': ['Thriller', 'Mystery'],
        'secondary_genres': ['Crime'],
        'themes': ['suspense', 'tension', 'twists', 'mystery'],
        'tfidf_terms': ['suspense', 'thriller', 'mystery', 'secret', 'twist', 'tension'],
    },
    'mystery': {
        'genres': ['Mystery'],
        'secondary_genres': ['Thriller', 'Crime'],
        'themes': ['mystery', 'investigation', 'clues', 'whodunit'],
        'tfidf_terms': ['mystery', 'detective', 'investigation', 'clue', 'secret', 'murder'],
    },
    'investigation': {
        'genres': ['Mystery', 'Crime', 'Thriller'],
        'secondary_genres': [],
        'themes': ['investigation', 'detective', 'police'],
        'tfidf_terms': ['investigation', 'detective', 'police', 'murder', 'crime', 'mystery'],
    },
    'psychological': {
        'genres': ['Thriller', 'Drama'],
        'secondary_genres': ['Mystery'],
        'themes': ['psychological', 'mind games', 'obsession'],
        'tfidf_terms': ['psychological', 'mind', 'obsession', 'thriller', 'memory', 'madness'],
    },
    'twist': {
        'genres': ['Thriller', 'Mystery'],
        'secondary_genres': [],
        'themes': ['plot twist', 'unexpected'],
        'tfidf_terms': ['twist', 'secret', 'mystery', 'thriller', 'surprise'],
    },
    'twists': {
        'genres': ['Thriller', 'Mystery'],
        'secondary_genres': [],
        'themes': ['plot twist', 'unexpected'],
        'tfidf_terms': ['twist', 'secret', 'mystery', 'thriller'],
    },

    # Sci-Fi & Fantasy & Adventure
    'space': {
        'genres': ['Sci-Fi', 'Adventure'],
        'secondary_genres': ['Drama'],
        'themes': ['space exploration', 'astronaut', 'galaxy', 'cosmos'],
        'tfidf_terms': ['space', 'astronaut', 'planet', 'galaxy', 'spaceship', 'sciencefiction'],
    },
    'futuristic': {
        'genres': ['Sci-Fi'],
        'secondary_genres': ['Action', 'Adventure'],
        'themes': ['futuristic technology', 'dystopia', 'future'],
        'tfidf_terms': ['future', 'futuristic', 'technology', 'sciencefiction', 'cyber'],
    },
    'aliens': {
        'genres': ['Sci-Fi'],
        'secondary_genres': ['Action', 'Adventure'],
        'themes': ['aliens', 'extraterrestrial', 'invasion'],
        'tfidf_terms': ['alien', 'extraterrestrial', 'invasion', 'space', 'sciencefiction'],
    },
    'alien': {
        'genres': ['Sci-Fi'],
        'secondary_genres': ['Action', 'Adventure'],
        'themes': ['aliens', 'extraterrestrial'],
        'tfidf_terms': ['alien', 'space', 'sciencefiction', 'planet'],
    },
    'fantasy': {
        'genres': ['Fantasy'],
        'secondary_genres': ['Adventure'],
        'themes': ['magic', 'mythical creatures', 'imaginary worlds', 'kingdoms'],
        'tfidf_terms': ['fantasy', 'magic', 'wizard', 'kingdom', 'dragon', 'myth', 'legend'],
    },
    'magic': {
        'genres': ['Fantasy'],
        'secondary_genres': ['Family', 'Adventure'],
        'themes': ['magic', 'wizardry', 'enchantment'],
        'tfidf_terms': ['magic', 'wizard', 'spell', 'fantasy', 'enchanted'],
    },
    'mythical': {
        'genres': ['Fantasy', 'Adventure'],
        'secondary_genres': ['Action'],
        'themes': ['mythology', 'mythical creatures', 'legend'],
        'tfidf_terms': ['myth', 'legend', 'god', 'fantasy', 'ancient', 'creature'],
    },
    'mythology': {
        'genres': ['Fantasy', 'Action'],
        'secondary_genres': ['Adventure', 'History'],
        'themes': ['mythology', 'ancient legend', 'epic'],
        'tfidf_terms': ['myth', 'legend', 'god', 'ancient', 'warrior', 'fantasy'],
    },
    'adventure': {
        'genres': ['Adventure'],
        'secondary_genres': ['Action', 'Fantasy'],
        'themes': ['expedition', 'journey', 'quest', 'survival'],
        'tfidf_terms': ['adventure', 'journey', 'quest', 'expedition', 'treasure', 'island'],
    },

    # Drama & Emotional
    'drama': {
        'genres': ['Drama'],
        'secondary_genres': [],
        'themes': ['emotional stories', 'life events', 'human relationships'],
        'tfidf_terms': ['drama', 'life', 'story', 'family', 'struggle'],
    },
    'emotional': {
        'genres': ['Drama'],
        'secondary_genres': ['Romance', 'Family'],
        'themes': ['emotional stories', 'heartfelt', 'human relationships'],
        'tfidf_terms': ['emotional', 'drama', 'love', 'family', 'heart', 'life', 'tear'],
    },
    'inspirational': {
        'genres': ['Drama'],
        'secondary_genres': ['Family', 'History'],
        'themes': ['inspiration', 'triumph', 'perseverance'],
        'tfidf_terms': ['inspire', 'dream', 'triumph', 'coach', 'struggle', 'hope', 'drama'],
    },
    'sports': {
        'genres': ['Drama'],
        'secondary_genres': ['Action'],
        'themes': ['sports', 'championship', 'underdog', 'athlete'],
        'tfidf_terms': ['sport', 'team', 'champion', 'coach', 'athlete', 'game', 'win'],
    },
    'war': {
        'genres': ['War', 'Drama'],
        'secondary_genres': ['Action', 'History'],
        'themes': ['war', 'soldiers', 'battlefield'],
        'tfidf_terms': ['war', 'soldier', 'army', 'battle', 'military', 'worldwar'],
    },
    'history': {
        'genres': ['History', 'Drama'],
        'secondary_genres': ['War', 'Action'],
        'themes': ['historical', 'period drama', 'true story'],
        'tfidf_terms': ['history', 'historical', 'empire', 'king', 'revolution', 'century'],
    },
    'historical': {
        'genres': ['History', 'Drama'],
        'secondary_genres': ['Action'],
        'themes': ['historical', 'period piece'],
        'tfidf_terms': ['history', 'historical', 'king', 'ancient', 'century'],
    },
    'documentary': {
        'genres': ['Documentary'],
        'secondary_genres': [],
        'themes': ['documentary', 'non-fiction', 'real life'],
        'tfidf_terms': ['documentary', 'interview', 'real', 'history'],
    },
    'music': {
        'genres': ['Music'],
        'secondary_genres': ['Drama', 'Romance'],
        'themes': ['music', 'musician', 'concert', 'song'],
        'tfidf_terms': ['music', 'band', 'singer', 'song', 'concert', 'musical'],
    },
    'musical': {
        'genres': ['Music', 'Romance'],
        'secondary_genres': ['Comedy', 'Family'],
        'themes': ['musical', 'singing', 'dance'],
        'tfidf_terms': ['musical', 'music', 'song', 'dance', 'stage'],
    },
}

# ---------------------------------------------------------------------------
# Language & Industry Synonym Mappings
# ---------------------------------------------------------------------------
LANGUAGE_SYNONYMS = {
    'telugu': ('te', 'Telugu'),
    'hindi': ('hi', 'Hindi'),
    'tamil': ('ta', 'Tamil'),
    'malayalam': ('ml', 'Malayalam'),
    'kannada': ('kn', 'Kannada'),
    'english': ('en', 'English'),
    'korean': ('ko', 'Korean'),
    'japanese': ('ja', 'Japanese'),
    'bengali': ('bn', 'Bengali'),
    'marathi': ('mr', 'Marathi'),
    'punjabi': ('pa', 'Punjabi'),
    'french': ('fr', 'French'),
    'spanish': ('es', 'Spanish'),
    'german': ('de', 'German'),
    'italian': ('it', 'Italian'),
    'chinese': ('zh', 'Chinese'),
    'mandarin': ('zh', 'Chinese'),
    'russian': ('ru', 'Russian'),
    'portuguese': ('pt', 'Portuguese'),
    'arabic': ('ar', 'Arabic'),
    'turkish': ('tr', 'Turkish'),
}

INDUSTRY_SYNONYMS = {
    'tollywood': 'tollywood',
    'bollywood': 'bollywood',
    'kollywood': 'kollywood',
    'mollywood': 'mollywood',
    'sandalwood': 'sandalwood',
    'hollywood': 'hollywood',
    'indian': 'indian',
    'indian cinema': 'indian',
    'south indian': 'south_indian',
    'korean cinema': 'korean',
    'k-drama': 'korean',
    'kdrama': 'korean',
    'japanese cinema': 'japanese',
    'anime': 'animation',
    'animation': 'animation',
}

INDUSTRY_TO_LANGUAGES = {
    'tollywood': {'te'},
    'bollywood': {'hi'},
    'kollywood': {'ta'},
    'mollywood': {'ml'},
    'sandalwood': {'kn'},
    'hollywood': {'en'},
    'korean': {'ko'},
    'japanese': {'ja'},
    'indian': {'te', 'hi', 'ta', 'ml', 'kn', 'bn', 'mr', 'pa'},
    'south_indian': {'te', 'ta', 'ml', 'kn'},
}

SUPPORTED_UI_LANGUAGES = {
    'all', 'te', 'telugu', 'hi', 'hindi', 'ta', 'tamil', 'ml', 'malayalam',
    'kn', 'kannada', 'en', 'english', 'ko', 'korean', 'ja', 'japanese',
    'fr', 'french', 'es', 'spanish', 'de', 'german', 'it', 'italian',
    'zh', 'chinese', 'bn', 'bengali', 'mr', 'marathi', 'pa', 'punjabi', 'other'
}

SUPPORTED_UI_INDUSTRIES = {
    'all', 'tollywood', 'bollywood', 'kollywood', 'mollywood', 'sandalwood',
    'hollywood', 'animation', 'indian', 'korean', 'japanese', 'other'
}

QUERY_STOP_WORDS = {
    'i', 'me', 'my', 'we', 'our', 'you', 'your', 'want', 'need', 'looking', 'look',
    'find', 'suggest', 'recommend', 'recommendation', 'recommendations', 'please',
    'show', 'give', 'watch', 'movie', 'movies', 'film', 'films', 'cinema', 'some',
    'good', 'best', 'top', 'great', 'nice', 'with', 'for', 'the', 'a', 'an', 'and',
    'or', 'of', 'in', 'on', 'to', 'that', 'which', 'are', 'is', 'like', 'type',
    'kind', 'style', 'mood', 'based', 'suitable', 'about', 'can', 'could', 'would',
    'should', 'prefer', 'preferred', 'something', 'anything', 'really', 'very',
}


def canonicalize_genre(genre_name):
    """Normalizes a genre string to a standard cine-match genre label."""
    if not genre_name:
        return ''
    clean = str(genre_name).strip()
    lower = clean.lower()
    if lower in GENRE_ALIASES:
        return GENRE_ALIASES[lower]
    return clean.title() if clean.islower() else clean


def extract_year_preferences(text):
    """Extracts optional year or year range from natural-language query."""
    lower = text.lower()
    year_from = None
    year_to = None

    # Pattern: between YYYY and YYYY / YYYY to YYYY / YYYY-YYYY
    range_match = re.search(r'\b(19\d{2}|20\d{2})\s*(?:-|to|and)\s*(19\d{2}|20\d{2})\b', lower)
    if range_match:
        y1, y2 = int(range_match.group(1)), int(range_match.group(2))
        return min(y1, y2), max(y1, y2)

    # Pattern: after/since/from YYYY
    after_match = re.search(r'\b(?:after|since|from)\s+(19\d{2}|20\d{2})\b', lower)
    if after_match:
        year_from = int(after_match.group(1))
        return year_from, None

    # Pattern: before/pre YYYY
    before_match = re.search(r'\b(?:before|pre|until)\s+(19\d{2}|20\d{2})\b', lower)
    if before_match:
        year_to = int(before_match.group(1))
        return None, year_to

    # Pattern: 90s, 80s, 2000s, 2010s, 2020s
    decade_match = re.search(r'\b(19\d0|20\d0|\d0)s\b', lower)
    if decade_match:
        dec = decade_match.group(1)
        if len(dec) == 2:
            d_num = int(dec)
            base = 1900 + d_num if d_num >= 30 else 2000 + d_num
        else:
            base = int(dec)
        return base, base + 9

    # Explicit standalone 4-digit year
    single_year = re.search(r'\b(19[2-9]\d|20[0-2]\d)\b', lower)
    if single_year:
        y = int(single_year.group(1))
        return y, y

    # Era keywords
    if any(w in lower for w in ['classic', 'retro', 'vintage', 'old movies', 'old films']):
        return None, 1999
    if any(w in lower for w in ['latest', 'recent', 'modern', 'new releases']):
        return 2018, None

    return None, None


def parse_user_preferences(query, language=None, industry=None, year_from=None, year_to=None):
    """
    Transparently parses a natural-language user preference query into structured
    genres, moods, themes, content keywords, language, industry, and year bounds,
    plus an expanded TF-IDF query string.
    """
    raw_query = str(query or '').strip()
    lower_query = re.sub(r'\s+', ' ', raw_query.lower()).strip()

    primary_genres = []
    secondary_genres = []
    moods = []
    themes = []
    tfidf_terms = []
    matched_phrases = []

    def add_unique(target_list, items):
        for item in items:
            if item and item not in target_list:
                target_list.append(item)

    # 1. Longest-first phrase matching
    remaining_text = lower_query
    for phrase in sorted(INTENT_PHRASE_MAPPINGS.keys(), key=len, reverse=True):
        pattern = r'\b' + re.escape(phrase) + r'\b'
        if re.search(pattern, remaining_text):
            info = INTENT_PHRASE_MAPPINGS[phrase]
            matched_phrases.append(phrase)
            add_unique(primary_genres, info.get('primary_genres', []))
            add_unique(secondary_genres, info.get('secondary_genres', []))
            add_unique(moods, info.get('moods', []))
            add_unique(themes, info.get('themes', []))
            add_unique(tfidf_terms, info.get('tfidf_terms', []))
            remaining_text = re.sub(pattern, ' ', remaining_text)

    # 2. Extract language and industry hints from natural language
    nl_language_code = None
    nl_language_name = None
    nl_industry = None

    for ind_phrase in sorted(INDUSTRY_SYNONYMS.keys(), key=len, reverse=True):
        if re.search(r'\b' + re.escape(ind_phrase) + r'\b', lower_query):
            nl_industry = INDUSTRY_SYNONYMS[ind_phrase]
            break

    for lang_word, (l_code, l_name) in LANGUAGE_SYNONYMS.items():
        if re.search(r'\b' + re.escape(lang_word) + r'\b', lower_query):
            nl_language_code = l_code
            nl_language_name = l_name
            break

    # 3. Token-level keyword & genre intent extraction
    tokens = re.findall(r"[a-zA-Z0-9-]+", remaining_text)
    content_keywords = []
    for tok in tokens:
        tok_clean = tok.strip('-')
        if not tok_clean or len(tok_clean) < 2:
            continue
        if tok_clean in LANGUAGE_SYNONYMS or tok_clean in INDUSTRY_SYNONYMS:
            # Language/industry words handled structurally; still keep anime/animation genre
            if tok_clean in KEYWORD_INTENT_MAP:
                info = KEYWORD_INTENT_MAP[tok_clean]
                add_unique(primary_genres, info.get('genres', []))
                add_unique(secondary_genres, info.get('secondary_genres', []))
                add_unique(themes, info.get('themes', []))
                add_unique(tfidf_terms, info.get('tfidf_terms', []))
            continue
        if tok_clean in KEYWORD_INTENT_MAP:
            info = KEYWORD_INTENT_MAP[tok_clean]
            add_unique(primary_genres, info.get('genres', []))
            add_unique(secondary_genres, info.get('secondary_genres', []))
            add_unique(themes, info.get('themes', []))
            add_unique(tfidf_terms, info.get('tfidf_terms', []))
            add_unique(content_keywords, [tok_clean])
        elif tok_clean not in QUERY_STOP_WORDS and not tok_clean.isdigit():
            add_unique(content_keywords, [tok_clean])
            add_unique(tfidf_terms, [tok_clean])

    # Remove secondary genres that are already in primary genres
    secondary_genres = [g for g in secondary_genres if g not in primary_genres]

    # 4. Reconcile explicit UI filters with NL-extracted filters
    # Explicit UI filters override NL-inferred filters when provided
    eff_language_code = nl_language_code
    eff_language_name = nl_language_name
    eff_language_mode = None  # 'exact', 'other', or None

    if language is not None and str(language).strip() != '':
        lang_val = str(language).strip().lower()
        if lang_val in ['all', 'all languages']:
            eff_language_code = nl_language_code
            eff_language_name = nl_language_name
        elif lang_val == 'other':
            eff_language_mode = 'other'
            eff_language_code = 'other'
            eff_language_name = 'Other Languages'
        elif lang_val in LANGUAGE_SYNONYMS:
            eff_language_code, eff_language_name = LANGUAGE_SYNONYMS[lang_val]
            eff_language_mode = 'exact'
        else:
            # Check ISO codes directly (e.g., 'te', 'hi', 'en')
            iso_match = next(((c, n) for _, (c, n) in LANGUAGE_SYNONYMS.items() if c == lang_val), None)
            if iso_match:
                eff_language_code, eff_language_name = iso_match
                eff_language_mode = 'exact'
            else:
                eff_language_code = lang_val
                eff_language_name = lang_val.title()
                eff_language_mode = 'invalid'

    if eff_language_code and not eff_language_mode:
        eff_language_mode = 'exact'

    eff_industry = nl_industry
    if industry is not None and str(industry).strip() != '':
        ind_val = str(industry).strip().lower()
        if ind_val not in ['all', 'all industries']:
            eff_industry = INDUSTRY_SYNONYMS.get(ind_val, ind_val)

    # If industry implies animation genre, include Animation in genres if none explicit
    if eff_industry == 'animation' and 'Animation' not in primary_genres:
        add_unique(primary_genres, ['Animation'])
        add_unique(secondary_genres, ['Family'])

    # 5. Year extraction
    nl_y_from, nl_y_to = extract_year_preferences(lower_query)
    eff_year_from = year_from if year_from not in (None, '') else nl_y_from
    eff_year_to = year_to if year_to not in (None, '') else nl_y_to

    # 6. Construct expanded TF-IDF query string
    # Include both spaced and collapsed genre tokens so it matches train_model.py vocabulary
    genre_tokens = []
    for g in primary_genres + secondary_genres:
        g_low = g.lower()
        genre_tokens.append(g_low)
        collapsed = re.sub(r'[^a-z0-9]', '', g_low)
        if collapsed != g_low:
            genre_tokens.append(collapsed)

    expanded_parts = []
    # Double-weight primary genres and core terms for strong TF-IDF alignment
    expanded_parts.extend([g.lower() for g in primary_genres] * 2)
    expanded_parts.extend(genre_tokens)
    expanded_parts.extend(content_keywords)
    expanded_parts.extend(tfidf_terms)
    expanded_parts.extend(themes)
    expanded_query = " ".join(expanded_parts).strip() or lower_query

    return {
        'raw_query': raw_query,
        'normalized_query': lower_query,
        'expanded_query': expanded_query,
        'primary_genres': primary_genres,
        'secondary_genres': secondary_genres,
        'all_genres': primary_genres + secondary_genres,
        'moods': moods,
        'themes': themes,
        'content_keywords': content_keywords,
        'matched_phrases': matched_phrases,
        'language_code': eff_language_code,
        'language_name': eff_language_name,
        'language_mode': eff_language_mode,
        'industry': eff_industry,
        'year_from': eff_year_from,
        'year_to': eff_year_to,
    }
