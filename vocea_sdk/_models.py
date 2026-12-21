"""Base de los modelos de respuesta.

Todo modelo es un `@dataclass` mutable que:

* convierte los nombres camelCase del cable a snake_case (`textContent` ->
  `text_content`); las claves de los mapas libres no se tocan;
* ignora los campos que no declara (la API solo añade, nunca renombra);
* deja en `None` los campos declarados que no llegaron (no es un error);
* conserva el JSON tal cual llegó en `raw` (no entra en `==` ni en `repr`).
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import Any, ClassVar, Mapping, TypeVar

from ._naming import camel_to_snake

M = TypeVar("M", bound="Model")

_FIELD_CACHE: dict[type, frozenset[str]] = {}


def _field_names(cls: type) -> frozenset[str]:
    names = _FIELD_CACHE.get(cls)
    if names is None:
        names = frozenset(f.name for f in fields(cls) if f.name != "raw")
        _FIELD_CACHE[cls] = names
    return names


@dataclass
class Model:
    """Raíz de los modelos. `raw` es la respuesta completa de la API."""

    raw: dict[str, Any] = field(default_factory=dict, compare=False, repr=False, kw_only=True)

    # campo -> (modelo anidado, ¿es una lista?)
    _nested: ClassVar[dict[str, tuple[type["Model"], bool]]] = {}

    @classmethod
    def from_dict(cls: type[M], data: Mapping[str, Any]) -> M:
        names = _field_names(cls)
        kwargs: dict[str, Any] = {name: None for name in names}
        for key, value in data.items():
            name = camel_to_snake(key)
            if name not in names and f"{name}_" in names:
                # `from`, `class`… : palabras reservadas de Python.
                name = f"{name}_"
            if name in names:
                kwargs[name] = value
        for name, (model, many) in cls._nested.items():
            value = kwargs.get(name)
            if value is None:
                continue
            if many:
                kwargs[name] = [model.from_dict(v) if isinstance(v, Mapping) else v for v in value]
            elif isinstance(value, Mapping):
                kwargs[name] = model.from_dict(value)
        obj = cls(**kwargs)
        obj.raw = dict(data)
        return obj


def model_list(model: type[M], data: Any, key: str | None = None) -> list[M]:
    """Lista de modelos desde una lista desnuda o desde `data[key]`."""
    if isinstance(data, Mapping):
        data = data.get(key) if key else None
    if not isinstance(data, list):
        return []
    return [model.from_dict(item) for item in data if isinstance(item, Mapping)]
