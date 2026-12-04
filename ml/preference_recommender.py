"""
CineMatch AI - Natural-Language Preference-Based Movie Recommendation Engine
----------------------------------------------------------------------------
Independent Mode B pipeline ("Find Movies Based on Your Preferences").
Reuses the existing fitted TF-IDF vectorizer, TF-IDF matrix, K-Means clustering
model, and processed dataset from MovieRecommender without retraining or
modifying Mode A (similar-movie recommendations).
"""

import os
import sys
import json
import re
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from config import Config
from ml.recommendation import MovieRecommender
from ml.world_cinema import WORLD_CINEMA_REGISTRY
from ml.preference_mapping import (
    PREFERENCE_SCORE_WEIGHTS,
    CANONICAL_GENRE_TO_TMDB_ID,
    INDUSTRY_TO_LANGUAGES,
    SUPPORTED_UI_LANGUAGES,
    SUPPORTED_UI_INDUSTRIES,
    canonicalize_genre,
    parse_user_preferences,
)

try:
    from services.tmdb_service import tmdb_service, LANGUAGE_MAP, INDUSTRY_MAP
except (ImportError, ModuleNotFoundError):
    from tmdb_service import tmdb_service, LANGUAGE_MAP, INDUSTRY_MAP

try:
    from services.json_sanitizer import sanitize_movie_dict
except (ImportError, ModuleNotFoundError):
    sanitize_movie_dict = lambda x: x

LANGUAGE_INDEX_PATH = os.path.join(BASE_DIR, 'data', 'movie_languages.json')


def _load_language_lookup():
    """Loads compact non-English language code map for the 4,800 local movies."""
    if os.path.exists(LANGUAGE_INDEX_PATH):
        try:
            with open(LANGUAGE_INDEX_PATH, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return {int(k): str(v) for k, v in data.items()}
        except Exception as e:
            print(f"[-] Warning loading movie_languages.json: {e}")
    return {}


def _build_candidate_text(movie):
    """Builds searchable lowercase text from a movie's metadata."""
    parts = [
        str(movie.get('title', '') or ''),
        str(movie.get('overview', '') or ''),
        str(movie.get('tagline', '') or ''),
        str(movie.get('genres_str', '') or ''),
        str(movie.get('keywords_str', '') or ''),
    ]
    kws = movie.get('keywords') or movie.get('keyword_list') or []
    if isinstance(kws, list):
        parts.append(" ".join(str(k) for k in kws))
    return " ".join(parts).lower()


def _extract_canonical_genres(movie):
    """Extracts and normalizes a movie's genre list."""
    raw = movie.get('genres') or movie.get('genre_list') or []
    if isinstance(raw, str):
        raw = [g.strip() for g in raw.split(',') if g.strip()]
    canonical = []
    for g in raw:
        cg = canonicalize_genre(g)
        if cg and cg not in canonical:
            canonical.append(cg)
    return canonical


def _infer_industry_from_metadata(lang_code, genres):
    """Infers industry label from dataset/API language & genre metadata (never from title)."""
    lang = (lang_code or 'en').lower()
    lang_to_ind = {
        'te': 'tollywood',
        'hi': 'bollywood',
        'ta': 'kollywood',
        'ml': 'mollywood',
        'kn': 'sandalwood',
        'en': 'hollywood',
        'ko': 'korean',
        'ja': 'japanese',
    }
    if lang in lang_to_ind:
        return lang_to_ind[lang]
    if 'Animation' in genres:
        return 'animation'
    return 'other'


class PreferenceRecommender:
    """
    Cached singleton engine for Mode B (Natural-Language Preference Recommendations).
    Reuses MovieRecommender's loaded TF-IDF vectorizer, TF-IDF matrix, K-Means model,
    and DataFrame without reloading .pkl files per request.
    """
    _instance = None

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, weights=None):
        self.weights = dict(weights or PREFERENCE_SCORE_WEIGHTS)
        self.base_recommender = MovieRecommender.get_instance()
        self.language_lookup = _load_language_lookup()

        self.wc_movies = []
        self.wc_tfidf_matrix = None
        self.local_movies = []
        self._prepare_catalog()

    def _prepare_catalog(self):
        """
        Prepares unified in-memory catalog views for World Cinema Registry and
        the 4,800-movie local TF-IDF dataset without altering underlying models.
        """
        # 1. Prepare World Cinema Registry entries (deduplicated by normalized title)
        seen_wc_titles = set()
        wc_tags_list = []
        for raw_m in WORLD_CINEMA_REGISTRY:
            title_norm = str(raw_m.get('title', '')).strip().lower()
            if not title_norm or title_norm in seen_wc_titles:
                continue
            seen_wc_titles.add(title_norm)

            m = dict(raw_m)
            genres = _extract_canonical_genres(m)
            m['canonical_genres'] = genres
            m['genres'] = genres
            m['genres_str'] = ", ".join(genres) if genres else (m.get('genres_str') or 'General')
            lang_code = str(m.get('language_code') or m.get('original_language') or 'en').lower()
            m['language_code'] = lang_code
            m['language_name'] = m.get('language_name') or LANGUAGE_MAP.get(lang_code, lang_code.upper())
            m['industry'] = str(m.get('industry') or _infer_industry_from_metadata(lang_code, genres)).lower()
            m['search_text'] = _build_candidate_text(m)
            m['source_type'] = 'local_ml'
            m['source_label'] = 'Local ML Engine'

            # Predict cluster using existing fitted TF-IDF + K-Means if available
            tags_str = (
                f"{m.get('overview', '')} {m.get('genres_str', '')} "
                f"{m.get('keywords_str', '')} {m.get('cast_str', '')} {m.get('director', '')}"
            )
            wc_tags_list.append(tags_str)
            if self.base_recommender.tfidf is not None and self.base_recommender.kmeans is not None:
                try:
                    vec = self.base_recommender.tfidf.transform([tags_str])
                    m['cluster'] = int(self.base_recommender.kmeans.predict(vec)[0])
                except Exception:
                    m['cluster'] = -1
            else:
                m['cluster'] = -1

            self.wc_movies.append(m)

        if wc_tags_list and self.base_recommender.tfidf is not None:
            try:
                self.wc_tfidf_matrix = self.base_recommender.tfidf.transform(wc_tags_list)
            except Exception:
                self.wc_tfidf_matrix = None

        # 2. Prepare indexed metadata view over the 4,800-movie local dataset
        df = self.base_recommender.df
        if self.base_recommender.is_loaded and df is not None:
            for idx, row in df.iterrows():
                mid = int(row.get('id', 0) or 0)
                title = str(row.get('title', '') or '').strip()
                if not mid or not title:
                    continue

                lang_code = self.language_lookup.get(mid, 'en').lower()
                lang_name = LANGUAGE_MAP.get(lang_code, lang_code.upper())

                raw_genres = row.get('genre_list')
                if not isinstance(raw_genres, list):
                    raw_genres = str(row.get('genres_str', '') or '').split(',')
                genres = []
                for g in raw_genres:
                    cg = canonicalize_genre(g)
                    if cg and cg not in genres:
                        genres.append(cg)

                keywords_list = row.get('keyword_list')
                if not isinstance(keywords_list, list):
                    keywords_list = [k.strip() for k in str(row.get('keywords_str', '') or '').split(',') if k.strip()]

                cast_list = row.get('cast_list')
                if not isinstance(cast_list, list):
                    cast_list = [c.strip() for c in str(row.get('cast_str', '') or '').split(',') if c.strip()]

                overview = str(row.get('overview', '') or '').strip()
                # Skip rows with severely insufficient metadata
                if not overview and not genres:
                    continue

                m_dict = {
                    'df_index': idx,
                    'id': mid,
                    'title': title,
                    'release_year': int(row.get('release_year', 0) or 0),
                    'release_date': str(row.get('release_date', '') or ''),
                    'runtime': int(row.get('runtime', 120) or 120),
                    'vote_average': float(row.get('vote_average', 0.0) or 0.0),
                    'vote_count': int(row.get('vote_count', 0) or 0),
                    'popularity': float(row.get('popularity', 0.0) or 0.0),
                    'director': str(row.get('director', 'Unknown') or 'Unknown'),
                    'genres': genres,
                    'canonical_genres': genres,
                    'genres_str': ", ".join(genres) if genres else 'General',
                    'keywords': keywords_list,
                    'keywords_str': str(row.get('keywords_str', '') or ''),
                    'cast': cast_list,
                    'cast_str': str(row.get('cast_str', '') or ''),
                    'overview': overview,
                    'tagline': str(row.get('tagline', '') or ''),
                    'cluster': int(row.get('cluster', 0) or 0),
                    'language_code': lang_code,
                    'language_name': lang_name,
                    'original_language': lang_name,
                    'industry': _infer_industry_from_metadata(lang_code, genres),
                    'source_type': 'local_ml',
                    'source_label': 'Local ML Engine',
                }
                m_dict['search_text'] = _build_candidate_text(m_dict)
                self.local_movies.append(m_dict)

    def _validate_inputs(self, query, language, industry, year_from, year_to, top_n):
        """Validates user query and filter inputs before running recommendations."""
        if not query or not str(query).strip():
            return False, "Please tell us what kind of movie you want (for example: 'I need a family entertainer' or 'Telugu action movies').", None

        clean_query = str(query).strip()
        if len(clean_query) < 2:
            return False, "Please enter at least 2 characters describing your movie preferences.", None

        # Validate language filter
        if language is not None and str(language).strip() != '':
            lang_low = str(language).strip().lower()
            if lang_low not in SUPPORTED_UI_LANGUAGES:
                return False, f"Unsupported language filter '{language}'. Choose All Languages, Telugu, Hindi, Tamil, Malayalam, Kannada, English, Korean, Japanese, or Other.", None

        # Validate industry filter
        if industry is not None and str(industry).strip() != '':
            ind_low = str(industry).strip().lower()
            if ind_low not in SUPPORTED_UI_INDUSTRIES:
                return False, f"Unsupported industry filter '{industry}'. Choose Tollywood, Bollywood, Kollywood, Mollywood, Sandalwood, Hollywood, Animation, or Other.", None

        # Validate year_from and year_to
        parsed_yf = None
        parsed_yt = None
        if year_from not in (None, ''):
            try:
                parsed_yf = int(year_from)
                if parsed_yf < 1900 or parsed_yf > 2035:
                    return False, f"Start year '{year_from}' must be between 1900 and 2035.", None
            except (TypeError, ValueError):
                return False, f"Invalid start year '{year_from}'. Please provide a valid 4-digit year.", None

        if year_to not in (None, ''):
            try:
                parsed_yt = int(year_to)
                if parsed_yt < 1900 or parsed_yt > 2035:
                    return False, f"End year '{year_to}' must be between 1900 and 2035.", None
            except (TypeError, ValueError):
                return False, f"Invalid end year '{year_to}'. Please provide a valid 4-digit year.", None

        if parsed_yf is not None and parsed_yt is not None and parsed_yf > parsed_yt:
            return False, f"Invalid year range: start year ({parsed_yf}) cannot be greater than end year ({parsed_yt}).", None

        try:
            n_val = int(top_n)
            if n_val < 1 or n_val > 50:
                n_val = max(1, min(50, n_val))
        except (TypeError, ValueError):
            n_val = 10

        return True, None, {
            'query': clean_query,
            'year_from': parsed_yf,
            'year_to': parsed_yt,
            'top_n': n_val,
        }

    def _matches_hard_filters(self, movie, parsed_prefs):
        """Checks language, industry, and release year constraints against metadata."""
        m_lang = (movie.get('language_code') or 'en').lower()
        m_ind = (movie.get('industry') or 'other').lower()
        m_genres = movie.get('canonical_genres') or _extract_canonical_genres(movie)
        m_year = int(movie.get('release_year', 0) or 0)

        # 1. Language filter
        req_lang_mode = parsed_prefs.get('language_mode')
        req_lang = parsed_prefs.get('language_code')
        if req_lang_mode == 'other':
            major_langs = {'te', 'hi', 'ta', 'ml', 'kn', 'en'}
            if m_lang in major_langs:
                return False
        elif req_lang_mode == 'exact' and req_lang:
            if m_lang != req_lang:
                return False

        # 2. Industry filter
        req_ind = parsed_prefs.get('industry')
        if req_ind and req_ind not in ['all', 'all industries']:
            if req_ind == 'animation':
                if 'Animation' not in m_genres:
                    return False
            elif req_ind == 'other':
                main_inds = {'tollywood', 'bollywood', 'kollywood', 'mollywood', 'sandalwood', 'hollywood', 'animation'}
                if m_ind in main_inds:
                    return False
            elif req_ind in INDUSTRY_TO_LANGUAGES:
                allowed_langs = INDUSTRY_TO_LANGUAGES[req_ind]
                if m_lang not in allowed_langs and m_ind != req_ind:
                    return False
            else:
                if m_ind != req_ind:
                    return False

        # 3. Year range filter
        y_from = parsed_prefs.get('year_from')
        y_to = parsed_prefs.get('year_to')
        if y_from is not None and (m_year == 0 or m_year < y_from):
            return False
        if y_to is not None and (m_year == 0 or m_year > y_to):
            return False

        return True

    def _score_candidate(self, movie, parsed_prefs, tfidf_cos_sim, target_cluster):
        """
        Scores a single candidate movie against parsed preferences using
        the documented configurable PREFERENCE_SCORE_WEIGHTS.
        Returns (accepted: bool, metrics: dict).
        """
        m_genres = movie.get('canonical_genres') or _extract_canonical_genres(movie)
        m_genres_low = {g.lower() for g in m_genres}
        search_text = movie.get('search_text') or _build_candidate_text(movie)

        primary_genres = parsed_prefs.get('primary_genres', [])
        secondary_genres = parsed_prefs.get('secondary_genres', [])
        all_req_genres = parsed_prefs.get('all_genres', [])
        content_keywords = parsed_prefs.get('content_keywords', [])
        themes_and_moods = parsed_prefs.get('themes', []) + parsed_prefs.get('moods', [])

        # Family-friendly conflict guard: if user wants Family/Children without Horror/Crime/Thriller,
        # reject Horror movies and pure Crime/Thriller movies so family results remain appropriate.
        wants_family = any(g in ['Family', 'Animation'] for g in primary_genres) or any(
            k in ['children', 'kids', 'family'] for k in content_keywords
        )
        wants_horror = 'Horror' in all_req_genres
        wants_crime_thriller = any(g in ['Crime', 'Thriller'] for g in primary_genres)
        if wants_family and not wants_horror and 'horror' in m_genres_low:
            return False, {}
        if wants_family and not wants_crime_thriller:
            if any(g in m_genres_low for g in ['crime', 'thriller']) and not any(g in m_genres_low for g in ['family', 'animation']):
                return False, {}

        # 1. Textual Similarity (TF-IDF Cosine Similarity scaled smoothly)
        textual_score = float(min(1.0, max(0.0, tfidf_cos_sim * 2.2)))

        # 2. Genre Match
        matched_primary = [g for g in primary_genres if g.lower() in m_genres_low]
        matched_secondary = [g for g in secondary_genres if g.lower() in m_genres_low]
        matched_genres = matched_primary + matched_secondary

        if primary_genres:
            p_ratio = len(matched_primary) / len(primary_genres)
            s_ratio = (len(matched_secondary) / len(secondary_genres)) if secondary_genres else 0.0
            genre_score = (0.85 * p_ratio + 0.15 * s_ratio) if secondary_genres else p_ratio
            # Slight boost if candidate satisfies ALL requested primary genres
            if len(matched_primary) == len(primary_genres) and len(primary_genres) >= 2:
                genre_score = min(1.0, genre_score + 0.10)
        elif secondary_genres:
            genre_score = len(matched_secondary) / len(secondary_genres)
        else:
            genre_score = 0.5  # Neutral when query contains no explicit genre cues

        # 3. Keyword Match
        matched_keywords = []
        for kw in content_keywords:
            if re.search(r'\b' + re.escape(kw.lower()) + r'\b', search_text):
                matched_keywords.append(kw)
        if content_keywords:
            keyword_score = len(matched_keywords) / len(content_keywords)
        else:
            keyword_score = textual_score * 0.8

        # 4. Theme / Mood Match
        matched_themes = []
        unique_themes = list(dict.fromkeys(themes_and_moods))
        for th in unique_themes:
            th_clean = th.lower().replace('-', ' ')
            if th_clean in search_text or any(w in search_text for w in th_clean.split() if len(w) > 3):
                matched_themes.append(th)
        if unique_themes:
            theme_score = min(1.0, len(matched_themes) / max(1, min(4, len(unique_themes))))
        else:
            theme_score = textual_score * 0.7

        # 5. Language / Industry Match
        has_lang_or_ind = bool(parsed_prefs.get('language_code') or parsed_prefs.get('industry'))
        lang_ind_score = 1.0 if has_lang_or_ind else 0.5

        # Strict Content Relevance Guard (prevent popular unrelated movies from leaking in)
        if all_req_genres:
            if len(matched_genres) == 0 and keyword_score < 0.30 and textual_score < 0.30:
                return False, {}
            # When 2+ primary genres are given (e.g., Romance + Comedy, Drama + Family),
            # require at least one primary genre match
            if not matched_primary and len(matched_secondary) == 0:
                return False, {}
        elif content_keywords:
            if keyword_score == 0.0 and textual_score < 0.15:
                return False, {}

        w = self.weights
        raw_relevance = (
            w['textual_similarity'] * textual_score +
            w['genre_match'] * genre_score +
            w['keyword_match'] * keyword_score +
            w['theme_mood_match'] * theme_score +
            w['language_industry'] * lang_ind_score
        )

        # Small K-Means cluster affinity tie-breaker (up to +0.03)
        in_target_cluster = (
            target_cluster is not None
            and movie.get('cluster') is not None
            and int(movie.get('cluster', -1)) == int(target_cluster)
        )
        if in_target_cluster:
            raw_relevance = min(1.0, raw_relevance + 0.03)

        # Minimum overall relevance floor
        if raw_relevance < 0.20:
            return False, {}

        relevance_percent = round(min(98.5, max(20.0, raw_relevance * 100.0)), 1)

        # Build honest, metadata-grounded explanation
        explanation = self._build_explanation(
            movie=movie,
            parsed_prefs=parsed_prefs,
            matched_genres=matched_genres,
            matched_keywords=matched_keywords,
            matched_themes=matched_themes,
        )

        return True, {
            'relevance_score': relevance_percent,
            'relevance_percent': relevance_percent,
            'relevance_label': f"{relevance_percent}% Relevance",
            # Provide similarity_score alias for card compatibility without mislabeling as accuracy
            'similarity_score': relevance_percent,
            'similarity_percent': relevance_percent,
            'raw_relevance': round(float(raw_relevance), 4),
            'textual_similarity': round(textual_score, 3),
            'genre_match_score': round(genre_score, 3),
            'keyword_match_score': round(keyword_score, 3),
            'theme_match_score': round(theme_score, 3),
            'in_target_cluster': in_target_cluster,
            'matched_genres': matched_genres,
            'matched_keywords': matched_keywords,
            'matched_themes': matched_themes[:3],
            'explanation': explanation,
        }

    def _build_explanation(self, movie, parsed_prefs, matched_genres, matched_keywords, matched_themes):
        """Constructs an explanation strictly grounded in actual matching movie metadata."""
        lang_name = movie.get('language_name') or ''
        req_lang = parsed_prefs.get('language_name')
        req_ind = parsed_prefs.get('industry')

        prefix = "Recommended because this"
        if (req_lang or req_ind) and lang_name:
            prefix = f"Recommended because this {lang_name}"

        reasons = []
        if matched_genres:
            if len(matched_genres) == 1:
                g_text = matched_genres[0]
            elif len(matched_genres) == 2:
                g_text = f"{matched_genres[0]} and {matched_genres[1]}"
            else:
                g_text = ", ".join(matched_genres[:-1]) + f", and {matched_genres[-1]}"
            reasons.append(f"matches your {g_text} preferences")

        theme_hits = []
        for item in matched_themes + matched_keywords:
            clean = item.strip().lower()
            if clean and clean not in [g.lower() for g in matched_genres] and clean not in theme_hits:
                theme_hits.append(clean)
        if theme_hits:
            t_text = " and ".join(theme_hits[:2])
            reasons.append(f"features {t_text} themes")

        if reasons:
            return f"{prefix} movie " + " and ".join(reasons) + "."
        return f"{prefix} movie aligns closely with your storyline and mood description."

    def _fetch_tmdb_discovery_supplement(self, parsed_prefs, existing_ids, existing_titles, top_n):
        """
        Uses TMDB /discover/movie ONLY when genuinely reachable (never falls back to
        local data masquerading as API data), and clearly labels results as external
        TMDB API Discovery.
        """
        params = {
            'sort_by': 'popularity.desc',
            'vote_count.gte': 10,
            'page': 1,
        }

        req_lang = parsed_prefs.get('language_code')
        req_ind = parsed_prefs.get('industry')
        if req_lang and req_lang != 'other':
            params['with_original_language'] = req_lang
        elif req_ind and req_ind in INDUSTRY_MAP:
            for k, v in INDUSTRY_MAP[req_ind].items():
                if k != 'label':
                    params[k] = v

        genre_ids = []
        for g in parsed_prefs.get('primary_genres', []):
            gid = CANONICAL_GENRE_TO_TMDB_ID.get(g)
            if gid and gid not in genre_ids:
                genre_ids.append(gid)
        if genre_ids:
            params['with_genres'] = ",".join(str(g) for g in genre_ids[:2])

        y_from = parsed_prefs.get('year_from')
        y_to = parsed_prefs.get('year_to')
        if y_from:
            params['primary_release_date.gte'] = f"{int(y_from)}-01-01"
        if y_to:
            params['primary_release_date.lte'] = f"{int(y_to)}-12-31"

        data = tmdb_service._make_request("/discover/movie", params)
        if not data or not data.get('results'):
            return []

        formatted = tmdb_service.format_movie_list(data['results'])
        api_candidates = []
        for item in formatted:
            cid = item.get('id')
            c_title = str(item.get('title', '') or '').strip().lower()
            if not cid or not c_title or int(cid) in existing_ids or c_title in existing_titles:
                continue

            genres = _extract_canonical_genres(item)
            item['canonical_genres'] = genres
            item['genres'] = genres
            item['genres_str'] = ", ".join(genres) if genres else 'General'
            item['industry'] = _infer_industry_from_metadata(item.get('language_code', 'en'), genres)
            item['search_text'] = _build_candidate_text(item)
            item['source_type'] = 'tmdb_discovery'
            item['source_label'] = 'TMDB API Discovery'

            # Compute TF-IDF similarity if vectorizer is available
            cos_sim = 0.0
            if self.base_recommender.tfidf is not None:
                try:
                    vecs = self.base_recommender.tfidf.transform([parsed_prefs['expanded_query'], item['search_text']])
                    cos_sim = float(cosine_similarity(vecs[0:1], vecs[1:2])[0][0])
                except Exception:
                    cos_sim = 0.0

            accepted, metrics = self._score_candidate(item, parsed_prefs, cos_sim, target_cluster=None)
            if accepted:
                item.update(metrics)
                existing_ids.add(int(cid))
                existing_titles.add(c_title)
                api_candidates.append(item)
                if len(api_candidates) >= top_n:
                    break

        return api_candidates

    def recommend_by_preferences(self, query, language=None, industry=None, year_from=None, year_to=None, top_n=10):
        """
        Main Mode B entry point: processes a natural-language preference query
        plus optional filters and returns ranked, explained movie recommendations.
        """
        valid, err_msg, clean_inputs = self._validate_inputs(query, language, industry, year_from, year_to, top_n)
        if not valid:
            return {
                'success': False,
                'status_code': 400,
                'error': err_msg,
                'recommendations': [],
                'count': 0,
            }

        clean_query = clean_inputs['query']
        eff_top_n = clean_inputs['top_n']

        # Step 2-4: Parse NL preferences & expand query using controlled synonym dictionary
        parsed = parse_user_preferences(
            clean_query,
            language=language,
            industry=industry,
            year_from=clean_inputs['year_from'],
            year_to=clean_inputs['year_to'],
        )

        # Step 5-6: Vectorize expanded query with existing fitted TF-IDF & compute cosine similarity
        tfidf = self.base_recommender.tfidf
        kmeans = self.base_recommender.kmeans
        tfidf_matrix = self.base_recommender.tfidf_matrix

        target_cluster = None
        local_sims = np.zeros(len(self.local_movies), dtype=float)
        wc_sims = np.zeros(len(self.wc_movies), dtype=float)

        if tfidf is not None:
            try:
                query_vec = tfidf.transform([parsed['expanded_query']])
                if kmeans is not None:
                    target_cluster = int(kmeans.predict(query_vec)[0])
                if tfidf_matrix is not None and len(self.local_movies) == tfidf_matrix.shape[0]:
                    local_sims = cosine_similarity(query_vec, tfidf_matrix).flatten()
                if self.wc_tfidf_matrix is not None and len(self.wc_movies) == self.wc_tfidf_matrix.shape[0]:
                    wc_sims = cosine_similarity(query_vec, self.wc_tfidf_matrix).flatten()
            except Exception as e:
                print(f"[-] Preference TF-IDF scoring fallback: {e}")

        # Step 7-9: Gather & score candidates with K-Means cluster shortlisting + automatic expansion
        cluster_candidates = []
        expanded_candidates = []
        seen_ids = set()
        seen_titles = set()

        def evaluate_pool(movies_list, sims_array):
            for idx, m in enumerate(movies_list):
                mid = int(m['id'])
                title_norm = m['title'].strip().lower()
                if mid in seen_ids or title_norm in seen_titles:
                    continue
                if not self._matches_hard_filters(m, parsed):
                    continue

                cos_sim = float(sims_array[idx]) if idx < len(sims_array) else 0.0
                accepted, metrics = self._score_candidate(m, parsed, cos_sim, target_cluster)
                if not accepted:
                    continue

                seen_ids.add(mid)
                seen_titles.add(title_norm)
                entry = dict(m)
                entry.pop('search_text', None)
                entry.update(metrics)
                if metrics.get('in_target_cluster'):
                    cluster_candidates.append(entry)
                else:
                    expanded_candidates.append(entry)

        # Prioritize curated World Cinema entries first when deduplicating so verified posters/languages win
        evaluate_pool(self.wc_movies, wc_sims)
        evaluate_pool(self.local_movies, local_sims)

        cluster_candidates.sort(
            key=lambda x: (x['relevance_score'], x.get('vote_average', 0.0), x.get('popularity', 0.0)),
            reverse=True,
        )
        if len(cluster_candidates) >= eff_top_n and not expanded_candidates:
            cluster_expanded = False
            scored_local = cluster_candidates
        elif len(cluster_candidates) >= eff_top_n * 2 and cluster_candidates[eff_top_n - 1]['relevance_score'] >= 70.0:
            # Sufficient high-relevance matches found directly in predicted K-Means cluster
            cluster_expanded = False
            scored_local = cluster_candidates
        else:
            # Expand to remaining dataset when cluster lacks sufficient relevant candidates
            cluster_expanded = True
            scored_local = cluster_candidates + expanded_candidates
            scored_local.sort(
                key=lambda x: (x['relevance_score'], x.get('vote_average', 0.0), x.get('popularity', 0.0)),
                reverse=True,
            )

        # Step 10: Supplement from live TMDB API ONLY if local matches are insufficient
        api_supplement = []
        if len(scored_local) < eff_top_n:
            needed = eff_top_n - len(scored_local)
            api_supplement = self._fetch_tmdb_discovery_supplement(
                parsed, seen_ids, seen_titles, top_n=needed
            )

        all_ranked = scored_local[:eff_top_n]
        if len(all_ranked) < eff_top_n and api_supplement:
            all_ranked.extend(api_supplement[:eff_top_n - len(all_ranked)])

        # Enrich final top N movies with poster URLs if available (using fast registry or TMDB)
        final_recs = []
        for rec in all_ranked:
            enriched = tmdb_service.enrich_movie(dict(rec), fetch_remote=(not rec.get('poster_url')))
            enriched['source_type'] = rec.get('source_type', 'local_ml')
            enriched['source_label'] = rec.get('source_label', 'Local ML Engine')
            final_recs.append(sanitize_movie_dict(enriched))

        has_local = any(r.get('source_type') == 'local_ml' for r in final_recs)
        has_api = any(r.get('source_type') == 'tmdb_discovery' for r in final_recs)

        if not final_recs:
            lang_msg = f" in {parsed['language_name']}" if parsed.get('language_name') else ""
            ind_msg = f" ({parsed['industry'].title()})" if parsed.get('industry') else ""
            return {
                'success': True,
                'status_code': 200,
                'mode': 'preference_based',
                'query': clean_query,
                'parsed_preferences': {
                    'primary_genres': parsed['primary_genres'],
                    'secondary_genres': parsed['secondary_genres'],
                    'moods': parsed['moods'],
                    'themes': parsed['themes'],
                    'content_keywords': parsed['content_keywords'],
                    'language': parsed['language_name'],
                    'industry': parsed['industry'],
                    'year_from': parsed['year_from'],
                    'year_to': parsed['year_to'],
                    'expanded_query': parsed['expanded_query'],
                },
                'pipeline_info': {
                    'predicted_cluster': target_cluster,
                    'cluster_expanded': cluster_expanded,
                    'score_weights': self.weights,
                    'has_local_ml_results': False,
                    'has_external_api_results': False,
                },
                'recommendations': [],
                'count': 0,
                'message': (
                    f"No sufficiently relevant movies were found{lang_msg}{ind_msg} matching '{clean_query}' "
                    f"in the local dataset. Try broadening your language, industry, or year filters."
                ),
            }

        source_summary = []
        if has_local:
            source_summary.append("Local ML Engine (TF-IDF, K-Means & Metadata Ranking)")
        if has_api:
            source_summary.append("TMDB API Discovery (External Supplement)")

        return {
            'success': True,
            'status_code': 200,
            'mode': 'preference_based',
            'source': 'hybrid_preference_ml' if (has_local and has_api) else ('tmdb_discovery' if has_api else 'local_preference_ml'),
            'source_label': " + ".join(source_summary),
            'query': clean_query,
            'parsed_preferences': {
                'primary_genres': parsed['primary_genres'],
                'secondary_genres': parsed['secondary_genres'],
                'moods': parsed['moods'],
                'themes': parsed['themes'],
                'content_keywords': parsed['content_keywords'],
                'language': parsed['language_name'],
                'industry': parsed['industry'],
                'year_from': parsed['year_from'],
                'year_to': parsed['year_to'],
                'expanded_query': parsed['expanded_query'],
            },
            'pipeline_info': {
                'predicted_cluster': target_cluster,
                'cluster_expanded': cluster_expanded,
                'local_matches_found': len(scored_local),
                'external_api_matches_found': len(api_supplement),
                'score_weights': self.weights,
                'has_local_ml_results': has_local,
                'has_external_api_results': has_api,
            },
            'recommendations': final_recs,
            'count': len(final_recs),
        }


def recommend_by_preferences(query, language=None, industry=None, year_from=None, year_to=None, top_n=10):
    """
    Public module-level function matching the requested API:
    recommend_by_preferences(query, language=None, industry=None, year_from=None, year_to=None, top_n=10)
    """
    engine = PreferenceRecommender.get_instance()
    return engine.recommend_by_preferences(
        query=query,
        language=language,
        industry=industry,
        year_from=year_from,
        year_to=year_to,
        top_n=top_n,
    )
