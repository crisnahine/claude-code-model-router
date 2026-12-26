# depot

Gates, lanes and parking at the ferry ports. Tier 3. Owned by fleet.

- The gate controllers are made by Holmbridge Systems. Their people maintain them, and try a new version on our staging
  before it goes to a port.
- The service itself deploys each change that is merged. A gate that loses its connection stays open, so a deployment
  holds up nobody.
- `integration` runs against two gates made of software. They are slower than real ones.

The ports have the number of the fleet team's on-call phone on the inside of each gate box.
