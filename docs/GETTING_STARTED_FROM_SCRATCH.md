# From a fresh machine to Grafana dashboards

A step-by-step path for a new user/machine: clone Ph2_ACF, clone DCAquery4IT,
read your module's eFuses with it, turn on CSV monitoring in your hardware
XML, run this stack, add the module to the cabling DB, and run a calibration -
ending with live register data in Grafana.

This assumes the central instance (Prometheus + Grafana, shared by everyone)
is already running on the VM. You're setting up your own machine to talk to
it, not setting up the VM itself.

## 1. Clone and build Ph2_ACF

```bash
git clone --recurse-submodules https://gitlab.cern.ch/cms_tk_ph2/Ph2_ACF.git
cd Ph2_ACF
mkdir build
source setup.sh
cd build
cmake ..
make -j8
```

## 2. Clone DCAquery4IT next to it

It has to sit as a sibling directory of `Ph2_ACF` (not inside it) - Ph2_ACF's
own `setup.sh` looks for `../dcaquery4it` relative to itself.

```bash
cd ../..                      # back out of Ph2_ACF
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
```

## 4. Run DCAquery4IT to read your module's eFuses

With your hardware connected and your hardware XML ready, go to the directory containing the hardware XML and run:

```bash
DCAquery4IT -f /path/to/your/hardware.xml
```

This reads each chip's eFuse (and the lpGBT's) straight off the connected
hardware via Ph2_ACF, looks the module and portcard up in DCA, and writes a
combined CSV next to your XML (`<xml-name>.csv` by default) with everything
you need for a later step. It takes a few minutes. Useful flags:

- `--logs` - print the full hardware/DCA logs instead of just a summary (also
  always saved to `<xml-name>.DCAquery4IT.log` either way)
- `--dummy-module-id ID` / `--dummy-portcard-id ID` - use a placeholder ID
  when the module/portcard isn't registered in DCA yet
- `--no-dca` - skip the DCA lookup entirely and use dummy identifiers (useful
  for a quick bench test with no DCA connectivity)

Open the output CSV - it has the module serial and each chip's eFuse, which
is exactly what step 7 asks for.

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

Open `config/paths.conf` and fill in `PH2ACF_MONITORING_CSV` - the absolute
path to the directory Ph2_ACF writes monitoring CSVs to for your run. It's
the same thing as `csv_output_directory` in `csvMonitoringSettings.conf`
(defaults to `monitoring_csv`), except written relative to your hardware
XML's own directory instead of absolute. It changes every run, so you'll
be setting this each time. For example, if your XML is at
`/home/you/run1/CMSIT.xml` and `csv_output_directory` is left at its
default, you'd put:

```
PH2ACF_MONITORING_CSV=/home/you/run1/monitoring_csv
```

Everything else already defaults correctly: `PH2ACF_MONITORING_CONFIG`
picks itself up from your sourced Ph2_ACF (step 3) the first time you run
`bin/bootstrap.sh`, `CABLING_DB_API_URL`/`CABLING_DB_API_KEY` are already
filled in for step 7, and the cabling DB host and "send data to the
central instance" settings point at the VM already.
Once the path is set run,

```bash
bin/bootstrap.sh    # one-time: downloads Grafana/Prometheus, renders config
bin/start_all.sh
```

If this is the very first machine ever sending data to the central
instance, the VM administrator needs to allow your machine through its
firewall once, with `scripts/allow_client.sh <your-ip> 9095 "<your
machine's name>"` run on the VM. This is separate from the cabling DB API
in step 7 - it's only for your own Prometheus forwarding its metrics to the
central one.

## 7. Add your module to the cabling DB

Run `scripts/cabling_db_client.sh` from your own machine. It talks to the
cabling DB API over HTTP, authenticated with the shared key you set in
step 6. Run it with no arguments for the same interactive prompts as
`add_module.sh`:

```
=== Observed module tool ===

Add or remove an observed module? [add/remove]: add
Section (TBPX/TFPX/TEPX): TBPX
Layer number: 2
Ring number: 3
Ladder (phi/rod position): 5

  Computed placement_key: ...
  Found: Module Type 2 (2 chips)

Module serial number: <YOUR_MODULE_SERIAL>
  chip0 efuse: <efuse0>
  chip1 efuse: <efuse1>

About to add:
  placement_key : ...
  module_serial : <YOUR_MODULE_SERIAL>
  chip0 efuse   : <efuse0>
  chip1 efuse   : <efuse1>

Commit this? [y/n]: y
```

or with arguments for the same result, no prompts:

```bash
scripts/cabling_db_client.sh add \
  --section TBPX --layer 2 --ring 3 --ladder 5 \
  --module-serial <YOUR_MODULE_SERIAL> \
  --chip-efuse <efuse0> <efuse1> <efuse2> <efuse3>
```

(`--plus-z` instead of `--ladder` for TFPX/TEPX.) `scripts/cabling_db_client.sh remove`
takes the same position flags to undo it, and `scripts/cabling_db_client.sh export
[--section S]` fetches the current cabling CSV(s) the same way.

Once added, this stack's cabling-DB sync picks the module up automatically
(it uses this same API) - nothing else to do for this step.

## 8. (Optional) Only monitor part of a run

By default every register is monitored for the whole run. To only monitor
during specific points of a calibration's progress (e.g. just the start
and end of a scurve), edit `Ph2_ACF/settings/csvMonitoringSettings.conf`
and uncomment that calibration's two lines:

```
calibration.scurve.monitor_schedule = percent
calibration.scurve.monitor_percent_windows = 0-10,90-100
```

## 9. Run a calibration with CMSITminiDAQ

```bash
CMSITminiDAQ -f /path/to/your/hardware.xml -c pixelalive
```

`-c`/`--calib` picks which calibration to run - e.g. `latency`, `pixelalive`,
`noise`, `scurve`, `gain`, `physics`, and others (`CMSITminiDAQ --help` lists
the full set). As long as `csvDump="1"` is set (step 5) and the stack is
running (step 6), every register value Ph2_ACF reads during the run gets
written to CSV, picked up by the exporter, and scraped by Prometheus within
a second or two.

## 10. Look at Grafana

While (or after) the calibration runs:

- Your own machine's dashboards: `http://localhost:<GRAFANA_HTTP_PORT>`
  (3333 by default)
- The shared, central dashboards (everyone's modules): the VM's Grafana URL

Open the "Inner Tracker 3D" dashboard, click your module, and you should see
its registers updating live. From there you can also open the Parts,
Interactive, and per-chip register dashboards for the same module.
