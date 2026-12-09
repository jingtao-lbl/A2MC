#!/bin/bash
# Make the BASE workspace of a DVM-DOS-TEM case with the model's own tools: its config, run mask, output switches and base parameter files.
#
# Run ONCE per case, before any run. A2MC's backend makes every run by copying this workspace's
# config/ and run-mask.nc and perturbing a copy of its parameters/, so what is set here is set
# for every run of the case. The recipe is the model developers' (models/dvmdostem/BUILD.md).
#
# Usage (the case's site config sourced, for the checkout and the base workspace):
#   source use_cases/DVM-DOS-TEM_<Case>/config/dvmdostem_<case>_config.sh && \
#     bash use_cases/DVM-DOS-TEM_<Case>/case_template/make_base_dir.sh <ENV> <DATASET> <ROW> <COLUMN>
#
#   ENV      the folder of the Python environment that holds the model's tools (pyddt-swd, ...)
#   DATASET  the driving dataset, a path or a folder name under the checkout's demo-data/
#   ROW COLUMN  the one pixel to run, as the dataset's y and x index
#
# It refuses to write over an existing base workspace.
set -eu

ENV_DIR=${1:?the folder of the Python environment holding pyddt-swd}
DATASET=${2:?the driving dataset}
ROW=${3:?the pixel row (y index)}
COL=${4:?the pixel column (x index)}
: "${A2MC_MODEL_PATH:?source the site config of the case first}"
: "${A2MC_DVMDOSTEM_BASE_DIR:?source the site config of the case first}"

BASE=$A2MC_DVMDOSTEM_BASE_DIR
[ -e "$BASE" ] && { echo "ERROR: $BASE exists; a base workspace is made once and not overwritten" >&2; exit 1; }
[ -d "$DATASET" ] || DATASET=$A2MC_MODEL_PATH/demo-data/$DATASET
[ -d "$DATASET" ] || { echo "ERROR: no driving dataset at $DATASET" >&2; exit 1; }
export PATH=$ENV_DIR/bin:$PATH

mkdir -p "$(dirname "$BASE")"
# pyddt-swd copies the checkout's parameters/ and config/ and writes the dataset's absolute paths
# into config/config.js. When the dataset holds several CO2 or fire files it picks one of each and
# says which: read config/config.js afterwards.
( cd "$A2MC_MODEL_PATH" && pyddt-swd --input-data-path "$DATASET" "$BASE" )
cd "$BASE"
pyddt-config --set IO.output_nc_eq 1 config/config.js                              # write equilibrium-stage output
pyddt-config --set calibration-IO.caldata_tree_loc "$BASE/caldata" config/config.js   # keep the model's scratch tree off the system temp
pyddt-runmask --reset --yx "$ROW" "$COL" run-mask.nc                               # one pixel
pyddt-outspec --enable-cal-vars config/output_spec.csv                             # the developers' calibration outputs, yearly

echo "base workspace made: $BASE"
echo "check: the input files config/config.js names, the stage settings (nfeed, dsl), and"
echo "       pyddt-outspec -s config/output_spec.csv against the case's targets"
