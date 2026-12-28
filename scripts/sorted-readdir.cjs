// Loaded into Node by build-configurator-web.sh. webpack takes files in the
// order in which the disk lists them, and that order decides how it splits the
// server's code. With sorted lists the split is the one in RatOS's own builds.
const fs = require('fs');

const name = (entry) => String(entry.name ?? entry);
const sorted = (list) => list.sort((a, b) => (name(a) < name(b) ? -1 : 1));

const { readdir, readdirSync } = fs;
fs.readdirSync = (...args) => sorted(readdirSync(...args));
fs.readdir = (...args) => {
	const callback = args.pop();
	return readdir(...args, (error, list) => callback(error, list && sorted(list)));
};
const readdirPromise = fs.promises.readdir;
fs.promises.readdir = async (...args) => sorted(await readdirPromise(...args));
