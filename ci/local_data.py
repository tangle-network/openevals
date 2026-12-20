"""In-memory prompt registry and dataset for the real evaluator runners."""

from functools import wraps
from uuid import uuid4

from langchain import embeddings
from langsmith import Client, schemas


def use_local_data():
    prompts = {}
    Client.push_prompt = lambda self, name, *, object, **kw: prompts.setdefault(name, object)
    Client.pull_prompt = lambda self, name, **kw: prompts[name]
    # OpenAIEmbeddings otherwise fetches a tokenizer vocabulary on first use.
    init = embeddings.init_embeddings

    @wraps(init)
    def local_embeddings(*args, **kwargs):
        return init(*args, **kwargs, check_embedding_ctx_length=False)

    embeddings.init_embeddings = local_embeddings

    def local_examples(evaluate):
        @wraps(evaluate)
        def run(client, target, *, data, **kwargs):
            if data != "json":
                raise ValueError("The local dataset is named json")
            dataset = uuid4()
            rows = [
                schemas.Example(id=uuid4(), dataset_id=dataset,
                                inputs={"a": 1, "b": b}, outputs={"a": 1, "b": 2})
                for b in [2, 3]
            ]
            return evaluate(client, target, data=rows, upload_results=False, **kwargs)

        return run

    Client.evaluate = local_examples(Client.evaluate)
    Client.aevaluate = local_examples(Client.aevaluate)
