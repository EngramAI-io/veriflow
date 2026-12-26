# Copy to $VERIFLOW_ROOT/site.sh and fill in. Never commit the copy: it names your allocation.
export VERIFLOW_ACCOUNT=                         # from the `accounts` command, such as abcd-dtai-gh
export VERIFLOW_ROOT=                            # a new directory of its own, such as /work/nvme/abcd/$USER/veriflow
VERIFLOW_MODULES="python/core/2026.12"           # plain Python 3.12 without its own PyTorch or CUDA. Check with `module avail python`
export CC=/opt/cray/pe/gcc-native/14/bin/gcc CXX=/opt/cray/pe/gcc-native/14/bin/g++     # used when the engine compiles kernels
