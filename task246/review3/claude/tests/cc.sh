# cc.sh HDRDIR args... : GCC 14.2.0 driver with the given libstdc++ headers. G14 = unpacked gcc-14.2.0 packages.
G=${G14:?set G14 to usr/ of the unpacked GCC 14.2.0 packages}; H=$1; shift
exec $G/bin/x86_64-linux-gnu-g++-14 -B$G/libexec/gcc/x86_64-linux-gnu/14/ -B$G/lib/gcc/x86_64-linux-gnu/14/ -nostdinc++ -I$H/first -isystem $H -isystem $G/include/x86_64-linux-gnu/c++/14 -isystem $H/backward "$@"
