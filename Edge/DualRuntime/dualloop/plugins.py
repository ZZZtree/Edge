from .skills import registry
from motion.runtime import Request, Runtime


def dispatch(nodes, r=None, sim=None, deadline=float("inf")):
    r = r or registry()
    if not r.sealed:
        raise ValueError("unsealed registry")
    requests = []
    for node in r.graph(nodes):
        skill = r.entries[node.token]
        if node.token not in r.handlers:
            raise ValueError("table skill needs visual context")
        name, target = r.handlers[node.token](node)
        resources = (
            tuple(x.format(side=node.side) for x in skill.resources) + node.extra
        )
        requests.append(
            Request(
                node.id,
                name,
                node.side,
                target,
                deps=node.deps,
                resources=resources,
                deadline=deadline,
            )
        )
    return (sim or Runtime()).run(requests)
