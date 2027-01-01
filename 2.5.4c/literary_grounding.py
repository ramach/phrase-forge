"""Small offline literary registry; exact evidence and editorially reviewed pairs.
No model-generated quotations or unrestricted morphological guessing.
"""
import re
from game_backend import make_puzzle, build_validated_hint_candidates, compute_difficulty
from lexicon.validators import source_pair_allowed

MODE = 'Source Grounded'
LINES = (
    "Shall I compare thee to a summer's day?",
    "Thou art more lovely and more temperate:",
    "Rough winds do shake the darling buds of May,",
    "And summer's lease hath all too short a date;",
    "Sometime too hot the eye of heaven shines,",
    "And often is his gold complexion dimm'd;",
    "And every fair from fair sometime declines,",
    "By chance or nature's changing course untrimm'd;",
    "But thy eternal summer shall not fade,",
    "Nor lose possession of that fair thou ow'st;",
    "Nor shall Death brag thou wander'st in his shade,",
    "When in eternal lines to time thou grow'st:",
    "So long as men can breathe or eyes can see,",
    "So long lives this, and this gives life to thee.",
)
# Public-domain Shakespeare text, manually transcribed; punctuation varies by edition.
SOURCE = {'title':'Sonnet 18', 'author':'William Shakespeare', 'edition':'Public-domain text; pilot transcription', 'url':'https://www.gutenberg.org/ebooks/1041'}
# Each pair has an editorially defensible relationship in its cited line.
# Tuple: line number, original word 1, original word 2, explanation.
PAIRS = (
 (1,'summer','day','The opening comparison is to a summer day.'),
 (2,'lovely','temperate','Both qualities describe the person addressed.'),
 (3,'rough','winds','The winds disturb the buds.'),
 (3,'darling','buds','The buds are described as darling.'),
 (3,'shake','buds','The winds shake the buds.'),
 (4,'summer','lease','Summer is described as having a limited lease.'),
 (4,'short','date','Summer has a short allotted duration.'),
 (5,'heaven','eye','The eye of heaven is a metaphor for the sun.'),
 (5,'heaven','shines','The eye of heaven shines.'),
 (6,'gold','complexion','The sun has a golden complexion.'),
 (7,'fair','declines','Beauty eventually declines.'),
 (8,'changing','course','Nature follows a changing course.'),
 (8,'nature','course','The course of nature brings change.'),
 (9,'eternal','summer','The beloved is promised an eternal summer.'),
 (9,'summer','fade','The eternal summer will not fade.'),
 (10,'lose','possession','The poem promises no loss of possession of beauty.'),
 (11,'death','brag','Death is personified as boasting.'),
 (11,'death','shade','The shade belongs to personified Death.'),
 (12,'eternal','lines','The poem promises endurance in eternal lines.'),
 (12,'lines','time','The lines preserve the beloved through time.'),
 (13,'men','breathe','The poem endures while people breathe.'),
 (13,'eyes','see','The poem endures while eyes can see.'),
 (14,'gives','life','The poem gives life to the beloved.'),
)
# Explicitly reviewed inflections only, not synonyms or new concepts.
FORMS = {'winds':('wind',), 'buds':('bud',), 'day':('days',), 'lease':('leases',), 'shines':('shine',), 'declines':('decline',), 'lines':('line',), 'eyes':('eye',), 'gives':('give',), 'men':('man',), 'fade':('fades',), 'shake':('shakes',), 'course':('courses',)}

def recognized(theme):
    return re.sub(r'[^a-z0-9 ]','',theme.lower()).strip() in {'sonnet 18','shakespeare sonnet 18','shakespeares sonnet 18','william shakespeare sonnet 18','sonnet xviii'}

def resolve_mode(theme, mode):
    from science_sources import recognized as science_theme
    return MODE if mode == 'Contextually Authentic' and (recognized(theme) or __import__('hybrid_retrieval').merchant_theme(theme) or science_theme(theme)) else mode

def tokens(line):
    return re.findall(r"[a-z]+(?:'[a-z]+)?", line.lower().replace('’',"'"))

def evidence_candidates():
    for n,a,b,reason in PAIRS:
        words = tokens(LINES[n-1])
        # Possessive summer's / nature's: explicit grammatical normalization.
        originals = [w if w in words else w+"'s" for w in (a,b)]
        if not all(w in words for w in originals):
            continue
        for x in (a,)+FORMS.get(a,()):
            for y in (b,)+FORMS.get(b,()):
                yield x,y,dict(SOURCE,line=n,passage=LINES[n-1],reason=reason, mappings=[{'word':x,'original':originals[0]},{'word':y,'original':originals[1]}])

def validated_grounded_item(a,b,evidence,min_letters=7,require_english=True,lexicon_profile='standard',is_sonnet=False):
    """The canonical local gameplay gate, shared by both literary workflows."""
    if not source_pair_allowed(a,b,lexicon_profile):
        return None
    if min(len(a),len(b))<3 or len(a)+len(b)<min_letters-1:
        return None
    p=make_puzzle(a,b,f'{a} {b}', grounded=True)
    solutions=build_validated_hint_candidates(p,min_letters,require_english,limit=200,lexicon_profile=lexicon_profile)
    if not solutions:
        return None
    method='editorial_pair_and_exact_text' if is_sonnet else 'hybrid_retrieval_and_exact_text'
    if evidence.get('source_kind') == 'scientific':
        method='scientific_editorial_pair_and_exact_text'
    return {'puzzle':p,'validated_candidates':solutions,
            'difficulty':compute_difficulty(p,min_letters,lexicon_profile=lexicon_profile),
            'metadata':{'literary_evidence':evidence,'context_review':{
                'mode':MODE,'method':method,'source_grounded':True,'reason':evidence['reason']}}}


def grounded_puzzles(theme, len_a=5, len_b=4, allow_swap=True, min_letters=7, require_english=True, lexicon_profile='standard', count=10):
    from hybrid_retrieval import merchant_theme, candidates as hybrid_candidates
    from science_sources import recognized as science_theme, grounded_science
    if science_theme(theme):
        return grounded_science(theme,len_a,len_b,allow_swap,min_letters,require_english,lexicon_profile,count)
    is_sonnet = recognized(theme)
    if not is_sonnet and not merchant_theme(theme):
        raise ValueError('Source Grounded supports Sonnet 18, The Merchant of Venice and Classical Physics (including classical/Newtonian mechanics). No unverified fallback is used.')
    lengths={(len_a,len_b)}
    if allow_swap: lengths.add((len_b,len_a))
    candidates=list(evidence_candidates()) if is_sonnet else hybrid_candidates(theme)
    if is_sonnet: candidates.sort(key=lambda t: ( (len(t[0]),len(t[1])) not in lengths, sum(m['word']!=m['original'] for m in t[2]['mappings']), abs(len(t[0])-len_a)+abs(len(t[1])-len_b)))
    results=[]; seen=set(); deferred=[]; passages=set(); scenes=set()
    for a,b,evidence in candidates:
        key=tuple(sorted((a,b)))
        if key in seen: continue
        item=validated_grounded_item(a,b,evidence,min_letters,require_english,lexicon_profile,is_sonnet)
        if item is None: continue
        seen.add(key)
        passage=evidence['line']; scene=(evidence.get('act'), evidence.get('scene'))
        if not is_sonnet and (passage in passages or scene in scenes):
            deferred.append(item)
            continue
        results.append(item); passages.add(passage); scenes.add(scene)
        if len(results)>=count: break
    for item in deferred:
        if len(results)>=count: break
        line=item['metadata']['literary_evidence']['line']
        if line not in passages:
            results.append(item); passages.add(line)
    for item in deferred:
        if len(results)>=count: break
        if item not in results: results.append(item)
    return results
