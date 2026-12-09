# Environment for building AND running ATS (built inside Amanzi) on NERSC Perlmutter CPU nodes.
#
# visibility: public
#
# Source it, never execute it:  source models/ats/build_scripts/perlmutter_env.sh
# The same file is sourced by the build (bootstrap_perlmutter.sh) and by every run script, so the
# binary always meets the MPI and runtime libraries it was linked against.
#
# Traps it avoids (models/ats/BUILD.md has the account):
#   * `module purge` breaks MODULEPATH on Perlmutter, so the CPU stack is selected with
#     `module load cpu` instead, which drops the GPU default (cudatoolkit, craype-accel-nvidia80).
#   * `cpe/25.09` pins PrgEnv-gnu 8.6.0, cray-mpich 9.0.1 and cray-libsci 25.09.0; loading
#     PrgEnv-gnu after it would revert those pins. Its default compiler is gcc-native/14, and GCC 13
#     is pinned explicitly because Amanzi's third-party library pins predate GCC 14.
#   * Amanzi's NERSC branch (config/SuperBuild/CMakeLists.txt) looks for LibSci under
#     $CRAY_PE_LIBSCI_PREFIX_DIR/lib, which cpe/25.09 no longer sets; it sets
#     $CRAY_LIBSCI_PREFIX_DIR. Without the export below, the BLAS search looks in /lib.
#
# Author: Jing Tao with Claude

module load cpu
module unload darshan
module load cpe/25.09
module load gcc-native/13.2
module load cmake/3.30.2

export CRAY_PE_LIBSCI_PREFIX_DIR="${CRAY_PE_LIBSCI_PREFIX_DIR:-${CRAY_LIBSCI_PREFIX_DIR:-}}"
