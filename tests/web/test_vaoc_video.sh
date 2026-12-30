#!/usr/bin/env bash
# Does the camera stop sending when one leaves the VAOC page (web-patches/0002)?
# Usage: test_vaoc_video.sh
# The page's own code runs in Chromium against the camera-streamer that RatOS
# installs on printers, with a still picture instead of a camera. The first run
# downloads and builds camera-streamer. Needs a build in build/web/fork.
source "$(dirname "${BASH_SOURCE[0]}")/../../scripts/lib.sh"
here="$ROOT/tests/web/vaoc_video"
work="$BUILD/web/vaoc-video"
camera="$BUILD/web/camera-streamer"
commit=f1627aa # what the owner's printer runs, RatOS 2.1.0
hook=src/app/_hooks/webrtc.ts
modules="$BUILD/web/fork/app/node_modules"
browser=ratos-klipper-update-browser
[ -x "$modules/.bin/esbuild" ] || die "run build-configurator-web.sh first"
docker image inspect "$browser" > /dev/null 2>&1 || die "run run_app.sh first, it makes the browser image"
ratos_image > /dev/null
docker build -q -t ratos-klipper-update-camera - > /dev/null <<'END' || die "cannot build the camera image"
FROM ratos-klipper-update-debian11
USER root
RUN apt-get -o Acquire::Check-Valid-Until=false update -qq \
	&& apt-get install -qq -y --no-install-recommends build-essential cmake pkg-config xxd libssl-dev git ffmpeg >/dev/null
END

if [ ! -x "$camera/camera-streamer" ]; then
	say "Building camera-streamer $commit"
	rm -rf "$camera"
	git clone -q https://github.com/ayufan/camera-streamer.git "$camera"
	git -C "$camera" -c advice.detachedHead=false checkout -q "$commit"
	git -C "$camera" submodule update -q --init --recursive
	# Without a camera there are no snapshots; go on without them
	sed -i '/"SNAPSHOT"/,/return -1;/s/return -1;/;/' "$camera/device/camera/camera_pipeline.c"
	docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$camera:/src" -w /src ratos-klipper-update-camera bash -euc '
		git config --global --add safe.directory "*"
		make version
		make -j4 USE_FFMPEG= USE_LIBCAMERA= USE_RTSP= camera-streamer
		ffmpeg -v error -y -f lavfi -i testsrc2=s=640x360 -frames:v 1 -c:v libx264 -profile:v baseline \
			-pix_fmt yuv420p -f h264 frame.h264' > "$BUILD/web/camera-streamer.log" 2>&1 ||
		die "camera-streamer does not build, see build/web/camera-streamer.log"
fi

rm -rf "$work"
mkdir -p "$work"/{ratos,fork}/src/app/_hooks
for version in ratos fork; do
	git -C "$UPSTREAM/ratos-configurator" show "$CONFIGURATOR_SOURCE_COMMIT:$hook" > "$work/$version/$hook"
done
GIT_CEILING_DIRECTORIES="$work" git -C "$work/fork" apply "$ROOT"/configurator/web-patches/0002-*.patch
echo 'export const getLogger = () => console;' > "$work/logger.ts"

run() { # <version>
	local dir="$work/$1" name="ratos-vaoc-video-$1-$$" status=0
	echo '{"compilerOptions": {"jsx": "react-jsx", "baseUrl": ".", "paths": {
		"@/app/_helpers/logger": ["../logger.ts"], "@/*": ["src/*"]}}}' > "$dir/tsconfig.json"
	NODE_PATH="$modules" "$modules/.bin/esbuild" "$here/page.tsx" --bundle --tsconfig="$dir/tsconfig.json" \
		--define:process.env.NODE_ENV='"development"' --log-level=warning --outfile="$dir/page.js"
	echo '<!doctype html><div id="root"></div><script src="/page.js"></script>' > "$dir/index.html"
	echo '<!doctype html><p>Another site' > "$dir/other.html"
	docker run -d --init --cpus 1 --name "$name" -v "$camera:/src" -w /src ratos-klipper-update-camera \
		./camera-streamer --camera-type=dummy --camera-path=/src/frame.h264 --camera-format=H264 \
		--camera-width=640 --camera-height=360 --camera-fps=30 --camera-nbufs=2 --camera-stream.disabled=1 --http-port=8080 > /dev/null
	sleep 2
	docker run --rm --init --network "container:$name" -v "$here:/test:ro" -v "$dir:/page:ro" "$browser" \
		python3 /test/check.py /page > "$dir/result.txt" 2>&1 || status=$?
	docker rm -f "$name" > /dev/null
	return "$status"
}
run ratos & ratos=$!
run fork & fork=$!
failed=0
status=0
wait "$ratos" || status=$?
wait "$fork" || failed=1
say "RatOS's page, which must leave streams behind"
[ "$status" = 3 ] || { echo "FAILED  it did not, so this check proves nothing"; failed=1; }
cat "$work/ratos/result.txt"
say "With the patch"; cat "$work/fork/result.txt"
exit "$failed"
