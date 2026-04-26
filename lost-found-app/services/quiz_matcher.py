from services.matching_service import get_embedding
import numpy as np


def cosine_similarity(a, b):
    return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))


def evaluate_answers(user_answers, correct_answers):
    scores = []

    for u, c in zip(user_answers, correct_answers):
        if not u or not c:
            scores.append(0)
            continue

        emb_u = get_embedding(u)
        emb_c = get_embedding(c)

        if emb_u is None or emb_c is None:
            scores.append(0)
            continue

        sim = cosine_similarity(emb_u, emb_c)
        scores.append(sim)

    avg_score = (sum(scores) / len(scores)) * 100 if scores else 0

    if avg_score >= 75:
        return avg_score, "VERIFIED ✅"
    elif avg_score >= 50:
        return avg_score, "REVIEW ⚠️"
    else:
        return avg_score, "FAILED ❌"
