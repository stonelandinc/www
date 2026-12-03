## Dev Setup

You'll need [hugo] to get this locally running. Clone the git repo.

### OSX
1. `brew install hugo`
1. `hugo server` in the folder where `config.toml` sits to get a local server running on localhost:1313.

### Linux
Install a current Hugo release from https://github.com/gohugoio/hugo/releases (the site is built with 0.135.0).

#### Deployment
Netlify builds the site with `hugo` on every push to `master` (see `netlify.toml`, which also pins the Hugo version).
The `public` folder is build output and is not committed.

### Make Changes
The `layouts` folder is where you'd make changes to the HTML.



