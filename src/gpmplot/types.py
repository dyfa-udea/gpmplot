"""Type aliases of the public API."""

from collections.abc import Iterable, Mapping, Sequence
from os import PathLike
from typing import Any, TypeAlias

#: Records: a sequence of mappings, one per record, or a pandas DataFrame.
#: It is ``Any`` because pandas is optional and a DataFrame is not a sequence of mappings.
Records: TypeAlias = Any
#: A nested style or presentation override, or the path of a JSON file with one.
StyleSource: TypeAlias = Mapping[str, Any] | str | PathLike[str] | None
#: Record IDs; each is compared as stripped text.
RecordIds: TypeAlias = Iterable[Any]
#: Two closed response intervals in original units: ((low_1, high_1), (low_2, high_2)).
Target: TypeAlias = Sequence[Sequence[float]]
