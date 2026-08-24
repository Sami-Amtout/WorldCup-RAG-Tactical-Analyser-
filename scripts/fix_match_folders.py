from pathlib import Path
import shutil

base = Path("data/raw/matches")

years = ["2018", "2022", "2026"]

wanted_stages = [
    "group_stage",
    "round_of_32",
    "round_of_16",
    "quarterfinal",
    "semifinal",
    "third_place",
    "final",
]

stage_aliases = {
    "quaterfinal": "quarterfinal",
    "ququaterfinal": "quarterfinal",
    "quarterfinal_raw_fake": "quarterfinal",
    "semi_final": "semifinal",
    "semi final": "semifinal",
}


def backup_path(path: Path) -> Path:
    candidate = path.with_name(path.name + ".backup_file")
    counter = 1

    while candidate.exists():
        candidate = path.with_name(path.name + f".backup_file_{counter}")
        counter += 1

    return candidate


for year in years:
    year_dir = base / year
    year_dir.mkdir(parents=True, exist_ok=True)

    for wrong_name, correct_name in stage_aliases.items():
        wrong_path = year_dir / wrong_name
        correct_path = year_dir / correct_name

        if not wrong_path.exists():
            continue

        correct_path.mkdir(parents=True, exist_ok=True)

        if wrong_path.is_dir():
            for item in wrong_path.iterdir():
                destination = correct_path / item.name

                if destination.exists():
                    destination = backup_path(destination)

                shutil.move(str(item), str(destination))

            wrong_path.rmdir()

        elif wrong_path.is_file():
            if wrong_path.stat().st_size == 0:
                wrong_path.unlink()
            else:
                shutil.move(str(wrong_path), str(backup_path(wrong_path)))

    for stage in wanted_stages:
        path = year_dir / stage

        if path.exists() and path.is_file():
            if path.stat().st_size == 0:
                path.unlink()
            else:
                shutil.move(str(path), str(backup_path(path)))

        path.mkdir(parents=True, exist_ok=True)


print("Done. Stage folders are ready.")

print("\nFolders:")
for path in sorted(base.glob("*/*")):
    if path.is_dir():
        print(path)

print("\nJSON files:")
for path in sorted(base.rglob("*.json")):
    print(path)
