import json
from course_pipeline.core import Store,Page
from course_pipeline.prepared_retrieval import PreparedRetrievalIndex
from course_pipeline.retrieval import hybrid_search
from course_pipeline.benchmark import evaluate

def make_store(tmp_path):
    directory=tmp_path/'sources';directory.mkdir()
    (directory/'lecture.pdf').write_bytes(b'lecture')
    store=Store(tmp_path/'db.sqlite')
    store.scan(directory)
    source=store.sources()[0]
    store.save_pages(source['source_id'],[
        Page(1,'Round Robin scheduling and processes',[],['probable_text_omission'],'hybrid'),
        Page(2,'Kernel interrupt signals and exceptions',[],[],'hybrid'),
        Page(3,'Process context switch and waiting time',[],[],'hybrid')],
        'hybrid',source['sha256'])
    return store,source

def test_prepared_index_keeps_ranking_and_legacy_result_keys(tmp_path):
    store,source=make_store(tmp_path)
    try:
        index=PreparedRetrievalIndex(store)
        expected = {'Round Robin': [1, 3, 2], 'kernel': [2], 'process context switch': [3, 1, 2]}
        for q, pages in expected.items():
            original=hybrid_search(store,q,limit=3)
            assert [hit['page'] for hit in original] == pages
            assert set(original[0]) == {'source', 'source_id', 'page', 'score', 'excerpt'}
            prepared=index.search(q,limit=3)
            assert [(r['page'],r['score']) for r in prepared]==[
                   (r['page'],r['score']) for r in original]
            assert all(r['source_sha256']==source['sha256'] for r in prepared)
            assert all(r['provenance_status']=='machine_extracted_unverified' for r in prepared)
        assert index.search('')==[]
        assert index.search('any',limit=0)==[]
    finally:
        store.conn.close()

def test_benchmark_reuses_one_index(monkeypatch,tmp_path):
    store,source=make_store(tmp_path)
    try:
        cases=[
            {'question':'Round Robin','expected':[{'source':'lecture.pdf','page':1}]},
            {'question':'kernel interrupt','expected':[{'source':'lecture.pdf','page':2}]}]
        dataset=tmp_path/'cases.json';dataset.write_text(json.dumps(cases))
        from course_pipeline import benchmark
        real=benchmark.PreparedRetrievalIndex
        seen=[]
        def counted(s):
            seen.append(1)
            return real(s)
        monkeypatch.setattr(benchmark,'PreparedRetrievalIndex',counted)
        result=evaluate(store,dataset,k=3)
        assert result['count']==2
        assert len(seen)==1
        assert result['hit_at_k']==1.0
    finally:
        store.conn.close()


def test_long_excerpt_covers_match_and_keeps_review_flag(tmp_path):
    store, source = make_store(tmp_path)
    with store:
        text = "פתיח " * 200 + "Example: TLB miss" + " suffix" * 90
        store.save_pages(source["source_id"], [Page(1, text, [], ["review"], "hybrid")],
                         "hybrid", source["sha256"])
        hit = PreparedRetrievalIndex(store).search("TLB miss")[0]
        assert "TLB miss" in hit["excerpt"] and hit["excerpt"] in text
        assert len(hit["excerpt"]) == 600
        assert hybrid_search(store, "TLB miss")[0]["excerpt"] == hit["excerpt"]
        assert hit["flags"] == ["review"]


def test_mixed_language_terms_and_ranking(tmp_path):
    from course_pipeline.retrieval import search_terms
    assert search_terms("מה ההבדל בין fork לבין exec?") == "fork exec?"
    assert search_terms("מה קורה ב־TLB miss?") == "TLB miss?"
    assert search_terms("מה קורה בהחלפת הקשר?") == "בהחלפת הקשר? החלפת"
    assert search_terms("מה ההבדל בין") == "מה ההבדל בין"
    assert search_terms("C++ x-86") == "C++ x-86"
    store, _ = make_store(tmp_path)
    with store:
        index = PreparedRetrievalIndex(store)
        for query in ("מה קורה ב־Round Robin?", "איך משתמשים ב-kernel mode?"):
            for weight in (0, .65, 1):
                actual = index.search(query, lexical_weight=weight)
                expected = hybrid_search(store, query, lexical_weight=weight)
                assert [(h["page"], h["score"]) for h in actual] == [
                    (h["page"], h["score"]) for h in expected]


def test_image_only_pages_do_not_break_prepared_search(tmp_path):
    store, source = make_store(tmp_path)
    with store:
        store.save_pages(source["source_id"], [Page(1, "", [], ["visual_review"], "hybrid")],
                         "hybrid", source["sha256"])
        assert PreparedRetrievalIndex(store).search("example") == []
        assert hybrid_search(store, "example") == []
