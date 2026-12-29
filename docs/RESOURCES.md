# Local resources

The base site, login, registration, status, Armory search, basic equipment, forums and administration work without the optional game catalogs. Missing modules remain unavailable or use text and generic art. Only use inputs you may process locally. Keep generated work outside the distribution and public directory. Never upload client archives or data to a converter.

## Inspection catalogs

Use the matching English 2.4.3 build 8606 client and your realm's authorized extraction tools. The input is the extracted dbc directory, not an MPQ directory. The generator expects WDBC records with the English string in the first locale slot. It checks record widths and talent relationships. It does not authenticate the client build.

Use a local read-only world reader and substitute actual paths and schema names. The protected client file has a [client] section with user and socket and mode 0600. Keep the export directory private. Choose an absent output directory.

```sh
umask 077
W="$HOME/fernweh-import"
mkdir -m 700 "$W"
DB="$HOME/reader.cnf"
DBC=/path/to/authorized/dbc
WORLD=mangos
mariadb --defaults-file="$DB" --protocol=socket -NB "$WORLD" \
  -e 'SELECT spell_id,prev_spell,first_spell,`rank`,req_spell FROM spell_chain ORDER BY spell_id' > "$W/chain.tsv"
mariadb --defaults-file="$DB" --protocol=socket -NB "$WORLD" \
  -e 'SELECT race,class FROM playercreateinfo ORDER BY race,class' > "$W/classes.tsv"
python3 -B tools/catalogs.py "$DBC" "$W/chain.tsv" "$W/packs"
python3 -B tools/races.py "$W/classes.tsv" "$W/packs/races.json"
```

The generator reads Talent, TalentTab, Spell, SpellIcon, SkillLine, Faction, CharTitles, gtCombatRatings, ItemDisplayInfo, SpellItemEnchantment, ItemSet, ItemRandomProperties, ItemRandomSuffix, SummonProperties, GemProperties, Map and AreaTable. It creates sheet, inspect7, talent_chains, talents, asc, recovery, zones and catalog JSON. All 27 talent trees, horizontal prerequisites, chain relationships and rank families must agree. It uses raw English spell descriptions. Some tokens remain unresolved. races.py supplies race and class availability from the local world and leaves extra racial and priest tooltip text empty. No game files are altered.

The optional tools/talent_catalog.py accepts a normalized export, the chain TSV and a fresh output directory instead. Use tools/talent_chains.py only with a matched sheet and layout. Optional trades.json takes four dictionaries keyed by spell or item ID for ranks, recipes, item names and specialties. See community/skills7.py. Without that operator-provided file, skill values still display but the personal recipe list is incomplete.

## World index and observations

Use separate, unprivileged importer identities. The DBA may review and apply the generated optional-readers.sql on the test instance after creating matching local OS users. Run only the relevant blocks. Alternatively use existing equivalent restricted readers. Do not give an importer write access to game tables or the portal login. Give it a protected copy of the profile TOML, the extracted data it needs and an empty private working directory outside the source tree. Use an operator-controlled handoff to copy the results to the web user. Do not share the runtime directory with importer accounts.

```sh
python3 -B tools/refresh.py library "$HOME/fernweh-preview.toml" "$DB" "$W/index" \
  --dbc "$DBC" --packs "$W/packs"
```

For terrain links append --maps followed by a permitted directory of MAPSs1.4 area grids. Incompatible or absent grids omit terrain relationships. CMaNGOS builds additionally expect compatible world spell tables. Inspect the generated library.db meta rows named missing and the builder output. Install library.db, ledger.json and the generated catalog JSON together while the portal is stopped. Run the following as the web user after privately transferring the files into its own staging directory.

```sh
R="$HOME/fernweh-run"
install -m 600 "$W"/packs/*.json "$R/packs/"
install -m 600 "$W/index/library.db" "$W/index/ledger.json" "$R/index/"
python3 -B manage.py verify "$R"
```

For history, use the observation identity with its own [client] file. Keep the working directory between runs. For ONE school labels make a read-only copy of library.db available there. Repeat every five minutes if desired, waiting for completion before copying the resulting realm.sqlite to the site's obs directory. Preserve the private history on upgrades. It may contain character identifiers. No timer or automatic rebuild watcher is installed. A rebuild request in the website requires an operator to run the importer.

```sh
python3 -B tools/refresh.py observe "$HOME/fernweh-preview.toml" "$HOME/observer.cnf" "$HOME/observations"
```

## Optional visual packs

Install permitted item icons in the runtime packs/icons directory using lowercase names from catalog.json plus .png. For spell icons use i6 followed by the numeric icon ID and .png. The default inspection pack advertises no custom icons. Missing icons use a decorative fallback. For approved portraits supply PORTRAIT_PACK as an absolute path to a directory containing manifest.json and reviewed image files before starting Gunicorn. See community/portraits.py for supported formats and size limits.

Site artwork can be selected in Realm Foundry from the included illustrations. For a local replacement, work in a separate source copy, supply your own reviewed WebPs under public/media, update community/heraldry.json with accurate URLs, credits and rights labels, and review affected CSS and templates. Keep original inventory and archives intact. Recheck origin, layout and CSP. Do not treat a working private asset as evidence of permission to share it.
