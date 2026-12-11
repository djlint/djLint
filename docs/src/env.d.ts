// What demo-lock.mjs built for the demo, which astro.config.mjs hands to the page.
interface ImportMetaEnv {
  readonly DEMO: {
    // The URLs of the archives, named after their content.
    readonly packages: string;
    readonly stdlib: string;
    // The version of djLint, and the commit the site was built from.
    readonly version: string;
  };
}
