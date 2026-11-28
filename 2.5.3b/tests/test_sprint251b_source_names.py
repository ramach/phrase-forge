from lexicon.validators import source_pair_allowed, lexicon_info

def test_character_source_pair_blocked():
    assert not source_pair_allowed("alice", "ford")
    assert not source_pair_allowed("ford", "alice")
    assert source_pair_allowed("alice", "ford", "standard_names")

def test_normal_source_pair():
    assert source_pair_allowed("tough", "call")
    assert source_pair_allowed("blind", "rage")

def test_surname_solution_blocked():
    assert not lexicon_info("tulloch", "standard")["accepted"]
    assert lexicon_info("tulloch", "standard_names")["accepted"]
