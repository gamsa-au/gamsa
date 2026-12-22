/* Makes static/explore/three/three-lib.min.js: just the parts of three.js r160 (MIT licence) that the 3D map
   (static/explore/clinic3d.js) uses, plus the four add-ons it needs, in one small file. About a quarter smaller than
   the whole library, so the map downloads and starts quicker, above all on phones.

   You only need this if clinic3d.js starts using a part of three.js it did not use before: build.py then stops
   with a message naming the part. To remake the file, from the repository folder:
       npm install --no-save three@0.160.0 esbuild@0.24
       node explore/make_three.mjs
   then commit the new three-lib.min.js. */
import {build} from 'esbuild';
import fs from 'fs';

const src = fs.readFileSync('static/explore/clinic3d.js', 'utf8');
const names = [...new Set([...src.matchAll(/THREE\.([A-Za-z_]\w*)/g)].map(m => m[1]))].sort();
const entry = `export {${names.join(',')}} from 'three';
export {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js';
export {RoundedBoxGeometry} from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
export {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';
export {mergeGeometries} from 'three/examples/jsm/utils/BufferGeometryUtils.js';
`;
await build({
  stdin: {contents: entry, resolveDir: process.cwd(), loader: 'js'},
  bundle: true, format: 'esm', minify: true, target: 'es2020', legalComments: 'none',
  banner: {js: '/* three.js r160 (MIT licence, see LICENSE.txt in this folder): only the parts the GAMSA 3D map uses. Made by explore/make_three.mjs; do not edit by hand. */'},
  outfile: 'static/explore/three/three-lib.min.js',
});
console.log(`three-lib.min.js written: ${names.length} three.js parts + 4 add-ons`);
