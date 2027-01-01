"""Small-sample shrinkage with a 30-day half life."""


def established(counts,weights,cfg):
    for (kind,value),weight in weights.most_common():
        count = counts[kind,value]
        score = weight/(weight+1)
        if count >= cfg["minimum_observations"] and score >= cfg["minimum_confidence"]:
            yield dict(kind=kind,value=value,count=count,confidence=round(score,3),origin="inferred")

