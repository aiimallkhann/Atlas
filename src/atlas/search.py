import numpy as np
import torch
import torch.nn.functional as F


def cosine_similarity(vec1, vec2):
    """Compute the cosine similarity between two 1D vectors (returns -1.0 to 1.0)."""
    # Convert input lists/sequences into NumPy arrays for vector math
    vc1 = np.array(vec1)
    vc2 = np.array(vec2)

    # Calculate each vector's length (L2 norm / magnitude)
    norm_vc1 = np.linalg.norm(vc1)
    norm_vc2 = np.linalg.norm(vc2)

    # Avoid division by zero if either vector is all zeros
    if norm_vc1 == 0 or norm_vc2 == 0:
        return 0.0

    # Cosine similarity = dot product divided by the product of their lengths
    return float(np.dot(vc1, vc2) / (norm_vc1 * norm_vc2))


def search_vectors(query_vector, chunk_data, top_k=5):
    """Find the top_k most similar text chunks to query_vector using PyTorch.

    Args:
        query_vector: Embedding vector for the user's search query.
        chunk_data: List of (chunk_text, chunk_vector) tuples.
        top_k: Maximum number of best-matching chunks to return.

    Returns:
        List of dicts sorted from highest to lowest similarity score:
        [{'score': float, 'chunk': str, 'index': int}, ...]
    """
    # Filter out missing or empty chunk vectors while remembering each chunk's
    # original position (`index`) in chunk_data so callers can map results back.
    valid = []
    for index, (chunk_text, chunk_vector) in enumerate(chunk_data):
        if chunk_vector is None or len(chunk_vector) == 0:
            continue
        valid.append({
            'index': index,
            'chunk_text': chunk_text,
            'chunk_vector': chunk_vector,
        })

    # Return early if there is nothing searchable, no query vector, or top_k <= 0
    if not valid or top_k <= 0 or query_vector is None or len(query_vector) == 0:
        return []

    # Disable gradient tracking (we are only doing search/inference, not training,
    # so this saves memory and makes tensor operations faster).
    with torch.no_grad():
        # 1D tensor of shape (embedding_dim,) for the search query
        query = torch.tensor(query_vector, dtype=torch.float32)

        # 2D matrix of shape (num_valid_chunks, embedding_dim) where each row is one chunk
        matrix = torch.tensor([item['chunk_vector'] for item in valid], dtype=torch.float32)

        # Normalize vectors to length 1 (unit vectors):
        # - dim=0 normalizes the single 1D query vector
        # - dim=1 normalizes each row (each chunk vector) independently
        # (F.normalize also handles zero vectors safely without producing NaN.)
        query = F.normalize(query, p=2, dim=0)
        matrix = F.normalize(matrix, p=2, dim=1)

        # Matrix-vector multiplication computes the dot product of every chunk row
        # with the query in one step. Because both are unit vectors, the dot product
        # equals cosine similarity! Result shape: (num_valid_chunks,)
        scores = matrix @ query

        # Clamp k so torch.topk doesn't fail when fewer than top_k valid chunks exist
        k = min(top_k, len(valid))

        # Pick the k highest similarity scores and their positions inside `valid`
        top_scores, top_indices = torch.topk(scores, k)

    # Convert tensor values back to plain Python types and attach the original
    # chunk text and original index from chunk_data.
    return [
        {
            'score': float(score.item()),
            'chunk': valid[idx.item()]['chunk_text'],
            'index': valid[idx.item()]['index'],
        }
        for score, idx in zip(top_scores, top_indices)
    ]