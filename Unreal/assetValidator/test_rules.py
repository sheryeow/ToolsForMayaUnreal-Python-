import rules

def main():
    failures = []
    passes = 0

    def check(label, got, want):
        nonlocal passes
        if got != want:
            failures.append(f"{label}: got {got!r}, want {want!r}")
        else:
            passes += 1

    #check split package
    check("split package", rules.split_package("/Game/Props/T"), ("/Game/Props", "T"))
    check("split package root", rules.split_package("/Game/T"), ("/Game", "T"))
    check("split package bare", rules.split_package("T"), ("", "T"))        
    
    # is_power_of_two
    check("pot 0", rules.is_power_of_two(0), False)
    check("pot 1", rules.is_power_of_two(1), True)
    check("pot 1024", rules.is_power_of_two(1024), True)
    check("pot 2205", rules.is_power_of_two(2205), False)

    # path segments: whole names only, never substrings
    check("segments", rules.path_segments("/Game/Props/Rock"), ["game", "props", "rock"])
    check("has segment", rules.path_has_segment("/Game/Props/T", "props"), True)
    check("plural is not a match", rules.path_has_segment("/Game/Backgrounds/T", "background"), False)
    check("sandbox match", rules.path_matches_any_segment("/Game/Developers/bob/T", ["Developers"]), "Developers")
    check("sandbox prefix is not a match", rules.path_matches_any_segment("/Game/DevelopersTools/T", ["Developers"]), None)

    # budgets: leftmost matching folder wins, root falls through
    table = rules.DEFAULT_CONFIG["texture_max_size"]
    check("budget props", rules.get_texture_budget("/Game/Props/Rock/T_Rock_BC", table), ("props", 1024))
    check("budget characters", rules.get_texture_budget("/Game/Characters/Hero/T", table), ("characters", 2048))
    check("budget plural", rules.get_texture_budget("/Game/Backgrounds/T", table), (None, None))
    check("budget root", rules.get_texture_budget("/Game/T", table), (None, None))

    check("rename remove space", rules.process_asset_name("SM My Sword", remove_space=True),"SMMySword")

    # finding: shape and severity guard
    item = rules.finding("A", "/Game", "x", rules.SEV_WARNING)
    check("finding keys", sorted(item), ["asset", "fixable", "issue", "path", "severity"])
    check("finding severity", item["severity"], rules.SEV_WARNING)
    try:
        rules.finding("A", "/Game", "x", "error")
        failures.append("severity guard: lowercase accepted")
    except ValueError:
        passes += 1
        pass
        
    # counts
    counts = rules.count_by_severity([item, item, rules.finding("B", "/Game", "y", rules.SEV_INFO)])
    check("counts", (counts[rules.SEV_WARNING], counts[rules.SEV_INFO], counts[rules.SEV_ERROR]), (2, 1, 0))

    if failures:
        for failure in failures:
            print("FAIL", failure)
        print(f"rules tests failed: {len(failures)} (passed {passes})")
        return 1

    print(f"rules tests passed: {passes}")
    return 0
    


if __name__ == "__main__":
    raise SystemExit(main())