# The printer's side of a configurator update: Debian 11, Node 18, user pi
FROM node:18.20.8-bullseye AS node
FROM ratos-klipper-update-debian11
RUN apt-get -o Acquire::Check-Valid-Until=false update -qq \
	&& apt-get install -qq -y --no-install-recommends curl iproute2 \
		sudo python3-venv libopenblas-base >/dev/null
COPY --from=node /usr/local /usr/local
RUN npm install -g pnpm@9.1.4 && echo 'RatOS 2.1.x' > /etc/ratos-release
USER pi
WORKDIR /home/pi
