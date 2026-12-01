import resolve from "@rollup/plugin-node-resolve";
import terser from "@rollup/plugin-terser";
import typescript from "@rollup/plugin-typescript";

export default {
  input: "src/recipesage-card.ts",
  output: {
    file: "../custom_components/recipesage/www/recipesage-card.js",
    format: "es",
    sourcemap: false,
  },
  plugins: [
    resolve(),
    typescript({ noEmit: false, include: ["src/**/*.ts"] }),
    terser({ format: { comments: false } }),
  ],
};
