"""Use the already loaded local embedding engine and a project-specific collection."""
def semantic_paths(root, objective):
    from core.developer.embedding_engine import embedding_engine
    if embedding_engine.model is None:
        return []
    from core.developer.vector_store import vector_store
    from core.developer.semantic_search import semantic_search
    if vector_store.client is None:
        return []
    names = {getattr(item, "name", item) for item in vector_store.client.list_collections()}
    if vector_store.collection_name(root) not in names:
        return []
    result = semantic_search.search(root.name, objective, top_k=5, registered_root=root)
    return [item["file_path"] for item in result.get("results", [])]
