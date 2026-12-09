# ecosys test fixtures

Four input files of the model's own sample case, `examples/sample_run/` of `https://github.com/jinyun1tang/ECOSYS` at commit `8e15619`, copied unchanged with `git show 8e15619:examples/sample_run/<file>`:

| file | what it is |
|---|---|
| `ndlf62` | a plant-type file (an evergreen shrub type): 16 READ records, 101 values, and one extra value on record 9 that the reader drops |
| `s022852` | a soil file: a 20-value header, then one record per variable across layers |
| `st022852` | a site file: six records, the last two the widths of the grid's one column and one row |
| `tp022852` | a topography file: one two-line block, eight values and the soil file's name |

They are redistributed under the model's license, kept beside them as `ECOSYS_LICENSE.txt` (Copyright 2019 Dr. Robert F. Grant). `tests/test_ecosys_parameter_files.py` reads them.
