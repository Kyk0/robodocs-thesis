/** Settings of ESLint: the recommended rules for JavaScript, React, hooks and accessibility. */
import js from "@eslint/js";
import jsxA11y from "eslint-plugin-jsx-a11y";
import react from "eslint-plugin-react";
import reactHooks from "eslint-plugin-react-hooks";
import globals from "globals";

export default [
  { ignores: ["dist/", "e2e-site/", "node_modules/"] },

  js.configs.recommended,
  react.configs.flat.recommended,
  react.configs.flat["jsx-runtime"],
  jsxA11y.flatConfigs.recommended,
  reactHooks.configs.flat.recommended,

  { files: ["**/*.{js,jsx,mjs}"], settings: { react: { version: "detect" } } },

  { files: ["src/**"], languageOptions: { globals: globals.browser } },
  { files: ["*.config.js", "mock/**", "scripts/**"], languageOptions: { globals: globals.node } },
  { files: ["test/**"], languageOptions: { globals: { ...globals.node, ...globals.browser } } },
  {
    files: ["scripts/screenshots.mjs"],
    languageOptions: { globals: { ...globals.node, ...globals.browser } },
  },

  {
    rules: {
      "no-unused-vars": ["error", { ignoreRestSiblings: true }],
      "react/prop-types": "off",
      "jsx-a11y/no-autofocus": "off",
    },
  },
];
