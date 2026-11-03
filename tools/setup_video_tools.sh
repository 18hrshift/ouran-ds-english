#!/usr/bin/env bash
set -euo pipefail
# Build isolated codec tools in WSL; never replace the system FFmpeg.
task_root=/var/tmp/amanda-video-tools
task_mobipeg_revision=4245f3e9f4ec91e0441e261feb5b46b205ff691e
task_x264_revision=bb3cb61ba5238046ef97816d3c78bedc8e547c63
mkdir -p "$task_root"
if [ ! -d "$task_root/x264/.git" ]; then
    git clone --depth 1 https://github.com/quatric/x264.git "$task_root/x264"
fi
if [ ! -d "$task_root/mobipeg/.git" ]; then
    git clone --depth 1 https://github.com/quatric/mobipeg.git "$task_root/mobipeg"
fi
for project in x264 mobipeg; do
    if [ "$project" = x264 ]; then revision=$task_x264_revision; else revision=$task_mobipeg_revision; fi
    if [ "$(git -C "$task_root/$project" rev-parse HEAD)" != "$revision" ]; then
        git -C "$task_root/$project" fetch --depth 1 origin "$revision"
        git -C "$task_root/$project" checkout --detach "$revision"
    fi
done
python3 /mnt/d/amanda/tools/patch_movie_demux.py "$task_root/mobipeg/libavformat/mods.c"
if [ ! -f "$task_root/x264-install/lib/libx264.a" ]; then
    cd "$task_root/x264"
    ./configure --prefix="$task_root/x264-install" --enable-static --enable-pic --disable-cli --disable-asm > "$task_root/x264-configure.log" 2>&1
    make -j4 > "$task_root/x264-build.log" 2>&1
    make install >> "$task_root/x264-build.log" 2>&1
fi
cd "$task_root/mobipeg"
PKG_CONFIG_PATH="$task_root/x264-install/lib/pkgconfig" ./configure \
    --disable-autodetect --disable-network --disable-doc --disable-debug \
    --disable-x86asm --disable-ffplay --disable-everything \
    --enable-gpl --enable-libx264 \
    --enable-protocol=file,pipe \
    --enable-demuxer=mods,wav,rawvideo,nut \
    --enable-muxer=mods,mo,wav,rawvideo,nut,null \
    --enable-decoder=mobiclip,vx_audio,fastaudio,adpcm_ima_nds,pcm_s16le,rawvideo \
    --enable-encoder=libx264,mobiclip,pcm_s16le,rawvideo \
    --enable-filter=scale,format,aresample,anull,null \
    > "$task_root/mobipeg-configure.log" 2>&1
make -j4 ffmpeg ffprobe > "$task_root/mobipeg-build.log" 2>&1
saved_tools=/mnt/d/amanda/work/video_subtitles/bin
mkdir -p "$saved_tools"
cp ffmpeg "$saved_tools/mobipeg-ffmpeg"
cp ffprobe "$saved_tools/mobipeg-ffprobe"
git rev-parse HEAD > "$saved_tools/mobipeg-commit.txt"
git -C "$task_root/x264" rev-parse HEAD > "$saved_tools/x264-commit.txt"
git diff -- libavformat/mods.c > "$saved_tools/retail-sx-demux.patch"
cp "$task_root/mobipeg-configure.log" "$saved_tools/"
./ffmpeg -hide_banner -encoders
