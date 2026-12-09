#!/bin/bash
# Build ATS inside Amanzi on NERSC Perlmutter with Amanzi's own bootstrap.sh.
#
# visibility: public
#
# usage: bootstrap_perlmutter.sh <amanzi source tree> <build root> <expected ATS commit> [parallel jobs]
#
#   <amanzi source tree>   an Amanzi clone at the anchor commit, with its src/physics/ats submodule
#                          ALREADY checked out at the commit to build (git submodule update --init,
#                          never --remote)
#   <build root>           where the third-party libraries (TPLs) and Amanzi are downloaded, built
#                          and installed: tpl-downloads/, tpl-build/, tpl-install/, amanzi-build/,
#                          amanzi-install/ (the ats binary lands in amanzi-install/bin/)
#   <expected ATS commit>  the commit the submodule must be at; the script refuses to build otherwise
#
# Why --ats_dev: without it, bootstrap.sh runs `git submodule update --init --remote` on the ATS
# submodule, which checks out ATS's latest master instead of the pinned commit, silently.
# --disable-geochemistry: at Amanzi 0fabde95e bootstrap.sh defaults geochemistry ON (line 140),
# which turns on PETSc, Alquimia, PFLOTRAN and CrunchTope together; a hydrology-only ATS needs none
# of them, and PETSc stays off with them. AMReX structured meshes are turned off because ATS does
# not use them.
# --enable-shared: Amanzi's NERSC branch defaults to static executables (bootstrap.sh
# define_nersc_options), and on Perlmutter that cannot configure HDF5: its FindMPI is handed
# MPI_HOME, finds cray-mpich's libmpi_gnu_123.so, and the `-static` test link then fails with
# "attempted static link of dynamic object", so HDF5 reports MPI_C not found (measured on job
# 60883310). A shared build links against the Cray programming environment, so every run sources
# perlmutter_env.sh to meet the same libraries, which the run template already does.
#
# A2MC_ATS_TPL_DOWNLOADS, if set, names an existing download cache to reuse instead of
# <build root>/tpl-downloads (the sources are the same whichever way the libraries are linked).
#
# Author: Jing Tao with Claude

set -euo pipefail

if [ $# -lt 3 ]; then
  sed -n '6,14p' "$0"; exit 2
fi
SRC=$(cd "$1" && pwd)
ROOT=$2
EXPECT=$3
NP=${4:-64}
HERE=$(cd "$(dirname "$0")" && pwd)

got=$(git -C "$SRC/src/physics/ats" rev-parse HEAD 2>/dev/null || echo none)
case "$got" in
  "$EXPECT"*) ;;
  *) echo "refusing to build: $SRC/src/physics/ats is at '$got', expected '$EXPECT'" >&2; exit 3 ;;
esac

set +u
# shellcheck disable=SC1091
source "$HERE/perlmutter_env.sh"
set -u

mkdir -p "$ROOT"

# One library directory for every third-party library. Amanzi's superbuild tells each dependent
# library that netcdf is in <tpl-install>/lib (config/SuperBuild/include/Build_NetCDF.cmake:92) but
# pins CMAKE_INSTALL_LIBDIR only for SuperLU, SuperLU_DIST and Xerces, so on SUSE, which Perlmutter
# runs, netcdf's own CMake installs into lib64 and SEACAS then fails to link .../lib/libnetcdf.so
# (job 60885220). lib64 is made a link to lib before anything installs. A build root an earlier run
# left with a real lib64 has its contents copied into lib, and the directory is renamed, not deleted.
case "$ROOT" in
  /?*) ;;
  *) echo "refusing to build: the build root must be an absolute path, got '$ROOT'" >&2; exit 2 ;;
esac
TI="$ROOT/tpl-install"
mkdir -p "$TI/lib"
if [ -d "$TI/lib64" ] && [ ! -L "$TI/lib64" ]; then
  cp -a "$TI/lib64/." "$TI/lib/"
  mv "$TI/lib64" "$TI/lib64.copied-into-lib.$(date +%Y%m%dT%H%M%S)"
fi
[ -e "$TI/lib64" ] || ln -s lib "$TI/lib64"

echo "== ATS build: amanzi $(git -C "$SRC" rev-parse --short HEAD), ats ${got:0:8}, $(date -Is)"
module list 2>&1

cd "$SRC"
./bootstrap.sh \
  --arch=NERSC --opt --parallel="$NP" --no-color \
  --with-c-compiler="$(command -v cc)" \
  --with-cxx-compiler="$(command -v CC)" \
  --with-fort-compiler="$(command -v ftn)" \
  --with-mpi="$MPICH_DIR" \
  --with-cmake="$(command -v cmake)" \
  --enable-ats_physics --disable-amanzi_physics --ats_dev \
  --disable-structured --disable-geochemistry --enable-shared \
  --tpl-download-dir="${A2MC_ATS_TPL_DOWNLOADS:-$ROOT/tpl-downloads}" \
  --tpl-build-dir="$ROOT/tpl-build" \
  --tpl-install-prefix="$ROOT/tpl-install" \
  --amanzi-build-dir="$ROOT/amanzi-build" \
  --amanzi-install-prefix="$ROOT/amanzi-install"

echo "== done $(date -Is)"
ls -l "$ROOT/amanzi-install/bin/ats"
