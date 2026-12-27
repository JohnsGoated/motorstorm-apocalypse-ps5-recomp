#!/bin/bash
# CMake calls the compiler through this, for flags that only some files get.
#   the translated game code and the SPU runtime: what the PC port's own launchers add (work/port/tools/ppu_cxx.sh, spu_cc.sh)
#   the busy game functions, the SPU programs and the runtime: how often each part runs in a race (profile/race.proftext.xz)
X=(); f=${!#}; PG=(-fprofile-use="$RACE_PROFILE" -Wno-profile-instr-out-of-date -Wno-profile-instr-unprofiled -Wno-backend-plugin -ffunction-sections -fsplit-machine-functions)
case $f in */src/recomp/ppu_recomp_*.cpp|*/src/recomp/hot_*.cpp) X+=(-mllvm -dom-tree-reachability-max-bbs-to-explore=1000);; */runtime/spu/spu_cold.c) X+=(-mllvm -x86-use-vzeroupper=0);; esac
case $f in */src/recomp/hot_*.cpp|*/port/spu/*/spu_recomp.c|*/ps3recomp/runtime/*.c|*/ps3recomp/runtime/*.cpp|*/ps3recomp/libs/*.c|*/ps3recomp/libs/*.cpp) [ -z "$RACE_PROFILE" ] || X+=("${PG[@]}");; esac
c=$1; shift; exec "$c" "${X[@]}" "$@"
