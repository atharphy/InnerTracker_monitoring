# From a fresh machine to Grafana dashboards

A step-by-step path for a new user/machine: clone Ph2_ACF, clone DCAquery4IT,
add your module to the cabling DB, turn on CSV monitoring in your hardware
XML, and run this stack - ending with live register data in Grafana.

This assumes the central instance (Prometheus + Grafana, shared by everyone)
is already running on the VM. You're setting up your own machine to talk to
it, not setting up the VM itself.

## 1. Clone and build Ph2_ACF

```bash
git clone https://gitlab.cern.ch/cmsinnertracker/Ph2_ACF.git
cd Ph2_ACF
git checkout myDev   # or whichever branch you're meant to run
mkdir build && cd build
cmake ..
make -j8
```

## 2. Clone DCAquery4IT next to it

It has to sit as a sibling directory of `Ph2_ACF` (not inside it) - Ph2_ACF's
own `setup.sh` looks for `../dcaquery4it` relative to itself.

```bash
cd ..                      # back out of Ph2_ACF
git clone https://gitlab.cern.ch/cms_tk_ph2/dcaquery4it.git
```

## 3. Source both setup scripts

Every time you open a new shell to work with Ph2_ACF, do this first - it's
what makes `PH2ACF_BASE_DIR` and the DCA tooling available:

```bash
cd Ph2_ACF
source setup.sh
cd ../dcaquery4it
source setup_dcaquery4it.sh
cd ../Ph2_ACF
```

## 4. Add your module to the cabling DB

This is done once per module, on the central VM, by whoever administers it
(not something your own machine needs direct DB access for). Give them your
module's section/position and each chip's eFuse code, and have them run
`./add_module.sh` either interactively or with arguments.

**Interactive** - run it with no arguments and answer each prompt:

```
=== Observed module tool ===

Add or remove an observed module? [add/remove]: add
Section (TBPX/TFPX/TEPX): TBPX
Layer number: 2
Ring number: 3
Ladder (phi/rod position): 5

  Computed placement_key: ...  (raw DetId: ...)
  Found: <device type> (4 chips)

Module serial number: <YOUR_MODULE_SERIAL>
  chip0 efuse: <efuse0>
  chip1 efuse: <efuse1>
  chip2 efuse: <efuse2>
  chip3 efuse: <efuse3>

About to add:
  placement_key : ...
  module_serial : <YOUR_MODULE_SERIAL>
  chip0 efuse   : <efuse0>
  ...
Commit this? [y/n]: y
```

For TFPX/TEPX, "Ladder" is replaced by "Which end? (+z/-z):" instead.

**With arguments** - same result, no prompts:

```bash
./add_module.sh \
  --section TBPX --layer 2 --ring 3 --ladder 5 \
  --module-serial <YOUR_MODULE_SERIAL> \
  --chip-efuse <efuse0> <efuse1> <efuse2> <efuse3>
```

(`--plus-z` instead of `--ladder` for TFPX/TEPX.) Add `--dry-run` to either
form first if you just want to see the computed placement without writing
anything, and `--remove` to take a module back out.

Once added, this stack's cabling-DB sync picks the module up automatically -
nothing else to do for this step.

## 5. Turn on CSV monitoring in your hardware XML

Open the XML file you run Ph2_ACF with and find the `<Monitoring ...>`
element. Add `csvDump="1"` to it:

```xml
<Monitoring type="RD53B" enable="1" silentRunning="0" csvDump="1">
```

This is the one Ph2_ACF-side setting you need per run - it's what makes
Ph2_ACF actually write the monitoring CSV files this stack reads from.

## 6. Set up this stack

```bash
git clone https://github.com/atharphy/InnerTracker_monitoring.git
cd InnerTracker_monitoring
cp config/paths.conf.example config/paths.conf
```

Open `config/paths.conf` and set the one thing it can't figure out on its
own:

- **`PH2ACF_MONITORING_CSV`** - the absolute path to the `monitoring_csv`
  directory Ph2_ACF writes to for your run (next to your hardware XML, inside
  whatever directory you run Ph2_ACF from). This is genuinely per-run, so
  there's no way to default it for you.

Everything else already defaults correctly for a normal setup:
`PH2ACF_MONITORING_CONFIG` auto-detects itself from your sourced Ph2_ACF
(step 3) the first time you run `bin/bootstrap.sh`, and the cabling DB host
and the "send data to the central instance" settings already point at the
VM out of the box.

```bash
bin/bootstrap.sh    # one-time: downloads Grafana/Prometheus, renders config
bin/start_all.sh
```

`bin/bootstrap.sh` also checks whether your machine can already reach the
cabling DB over SSH. If it can't, it generates a key and prints the exact
command to send to whoever administers the VM - they run it once
(`scripts/allow_ssh_key.sh "<your key>" "<your machine's name>"`) and you're
trusted from then on.

If this is the very first machine ever sending data to the central instance,
the VM administrator also needs to allow your machine through its firewall
once, with `scripts/allow_client.sh <your-ip> 9095 "<your machine's name>"`
run on the VM.

## 7. Run a calibration and look at Grafana

Run any calibration from Ph2_ACF as usual (e.g. `CMSITminiDAQ -f
<your.xml> -c pixelalive`). While it's running:

- Your own machine's dashboards: `http://localhost:<GRAFANA_HTTP_PORT>`
  (3333 by default)
- The shared, central dashboards (everyone's modules): the VM's Grafana URL

Open the "Inner Tracker 3D" dashboard, click your module, and you should see
its registers updating live. From there you can also open the Parts,
Interactive, and per-chip register dashboards for the same module.
