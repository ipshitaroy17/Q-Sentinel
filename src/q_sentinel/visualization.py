"""Save circuit diagrams and measurement histograms for the Day 1 report."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # Save images in scripts and CI without opening a window.

import matplotlib.pyplot as plt
from qiskit import QuantumCircuit
from qiskit.visualization import plot_histogram

from q_sentinel.circuits import STATES, build_state_circuit, prepare_bb84_state


def save_day9_figures(rows: list[dict], output_dir: Path) -> dict[str, str]:
    """Plot actual message sizes, candidate bit use, and one round trip."""
    figures = {}

    def save(fig, name):
        figures[name] = f"{name}.png"
        fig.savefig(output_dir / figures[name], dpi=220)
        plt.close(fig)

    labels = ["HELLO", "Hello World", "Quantum Computing", "Unicode + emoji"]
    x = list(range(len(rows)))
    fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
    order = sorted(rows, key=lambda row: row["utf8_bytes"])
    ax.plot([row["utf8_bytes"] for row in order],
            [row["required_key_bits"] for row in order], "o-", color="#136c83")
    ax.set(xlabel="UTF-8 message size (bytes)", ylabel="Required candidate bits")
    ax.grid(alpha=.25)
    save(fig, "message_size_key_bits")

    fig, ax = plt.subplots(figsize=(9, 4.6), layout="constrained")
    fields = ("transmitted_signals", "sifted_bits", "disclosed_bits", "consumed_bits", "unused_bits")
    names = ("Transmitted", "Sifted", "Disclosed", "Consumed", "Unused")
    for index, (field, name) in enumerate(zip(fields, names, strict=True)):
        ax.bar([i + (index - 2) * .15 for i in x], [row[field] for row in rows],
               width=.15, label=name)
    ax.set(xticks=x, xticklabels=labels, ylabel="Signals or bits")
    ax.legend(ncol=3, frameon=False)
    ax.grid(axis="y", alpha=.25)
    ax.set_axisbelow(True)
    save(fig, "message_bit_accounting")

    row = rows[0]
    fig, ax = plt.subplots(figsize=(9, 2.7), layout="constrained")
    ax.set_axis_off()
    for loc, title, value in (
        (.12, "Plaintext", row["plaintext"]),
        (.50, "Ciphertext (hex)", row["ciphertext_hex"]),
        (.88, "Recovered text", row["decrypted"]),
    ):
        ax.text(loc, .75, title, transform=ax.transAxes, ha="center", color="#20475b")
        ax.text(loc, .50, value, transform=ax.transAxes, ha="center", va="center",
                fontfamily="monospace", fontsize=13,
                bbox={"boxstyle": "round,pad=.55", "facecolor": "#e6f3f5", "edgecolor": "#136c83"})
    for start, end, owner in ((.23, .36, "Alice"), (.64, .76, "Bob")):
        ax.annotate("", xy=(end, .50), xytext=(start, .50), xycoords="axes fraction",
                    arrowprops={"arrowstyle": "->", "color": "#20475b"})
        ax.text((start + end) / 2, .36, f"{owner} XOR", transform=ax.transAxes, ha="center")
    ax.text(.50, .12, f"{row['consumed_bits']} matching undisclosed bits used once",
            transform=ax.transAxes, ha="center", color="#20475b")
    save(fig, "message_round_trip")
    return figures


def save_day8_figures(
    summary: list[dict], samples: list[dict], raw: list[dict], output_dir: Path,
) -> dict[str, list[str]]:
    """Render benchmark means, intervals, and measured distributions."""
    import numpy as np

    figures = {}
    colors = ("#196e91", "#b45309", "#773e82")

    def group(label):
        return [row for row in summary if row["group"] == label]

    def values(rows, key, scale=1):
        return np.array([row[key] if row[key] is not None else np.nan for row in rows]) * scale

    def new():
        fig, ax = plt.subplots(figsize=(8.5, 4.8), layout="constrained")
        ax.grid(axis="y", alpha=.25)
        ax.set_axisbelow(True)
        return fig, ax

    def finish(fig, ax, name, xlabel, ylabel, thresholds=()):
        for threshold in thresholds:
            ax.axhline(100 * threshold, linestyle="--", color="#ad2236",
                       label=f"{threshold:.0%} illustrative threshold")
        ax.set(xlabel=xlabel, ylabel=ylabel)
        if ax.get_legend_handles_labels()[0]:
            ax.legend(frameon=False, fontsize=9)
        paths = [f"{name}.png", f"{name}.svg"]
        fig.savefig(output_dir / paths[0], dpi=300)
        fig.savefig(output_dir / paths[1])
        plt.close(fig)
        figures[name] = paths

    def intervals(ax, rows, x, key, low, high, color, label=None):
        y = values(rows, key, 100)
        ax.plot(x, y, "o-", color=color, label=label, markersize=5)
        lo, hi = values(rows, low, 100), values(rows, high, 100)
        valid = np.isfinite(lo) & np.isfinite(hi) & np.isfinite(y)
        if valid.any():
            ax.errorbar(x[valid], y[valid], yerr=[y[valid] - lo[valid], hi[valid] - y[valid]],
                        fmt="none", color=color, capsize=4)

    def qber(ax, rows, x, color, label):
        intervals(ax, rows, x, "mean_qber", "mean_qber_ci95_low", "mean_qber_ci95_high", color, label)

    def abort(ax, rows, x):
        intervals(ax, rows, x, "abort_frequency", "abort_wilson95_low", "abort_wilson95_high",
                  colors[1], "Abort frequency (95% Wilson CI)")
        ax.set_ylim(-3, 105)

    def thresholds(rows):
        return sorted({row["threshold"] for row in rows})

    interception, noise, combined, performance = (group(g) for g in
                                                   ("interception", "noise", "combined", "performance"))
    for rows, xkey, prefix, xlabel in (
        (interception, "interception", "interception", "Eve interception probability (%)"),
        (noise, "gate_depolarizing", "noise", "Gate and readout setting (%)"),
    ):
        if not rows:
            continue
        rows.sort(key=lambda row: row[xkey])
        x = values(rows, xkey, 100)
        fig, ax = new()
        qber(ax, rows, x, colors[0], "Mean sample QBER (95% t CI)")
        ax.plot(x, values(rows, "mean_full_error_simulator_only", 100), "s:", color=colors[2],
                label="Mean full sifted error (simulator only)")
        if prefix == "interception":
            ax.plot(x, values(rows, "theoretical_error", 100), "k--", label="Ideal intercept-resend theory")
        finish(fig, ax, f"{prefix}_mean_qber", xlabel, "Bit error rate (%)", thresholds(rows))
        fig, ax = new()
        abort(ax, rows, x)
        finish(fig, ax, f"{prefix}_abort_frequency", xlabel, "Abort frequency (%)")

    if combined:
        matched = {row["interception"] for row in combined}
        ideal = [row for row in interception if row["interception"] in matched]
        fig, ax = new()
        for rows, color, label in ((ideal, colors[0], "Interception only"),
                                   (combined, colors[1], "Interception + hardware noise")):
            if rows:
                qber(ax, rows, values(rows, "interception", 100), color, label)
        finish(fig, ax, "combined_mean_qber", "Eve interception probability (%)", "Mean QBER (%)",
               thresholds(combined))

    distributions, labels = [], []
    for row in interception + noise + combined:
        observed = [100 * trial["sample_qber"] for trial in raw if trial["condition"] == row["condition"]
                    and trial.get("sample_qber") is not None and trial["status"] == "completed"]
        if observed:
            distributions.append(observed)
            labels.append(row["condition"])
    if distributions:
        fig, ax = new()
        boxes = ax.boxplot(distributions, patch_artist=True)
        for box in boxes["boxes"]:
            box.set_facecolor("#a9d1e1")
        ax.set_xticks(range(1, len(labels) + 1), labels)
        finish(fig, ax, "qber_distributions", "Condition ID (see benchmark configuration)",
               "Sample QBER (%)", thresholds(interception + noise + combined))

    if samples:
        x = values(samples, "requested_size")
        fig, ax = new()
        ax.plot(x, values(samples, "mean_absolute_error", 100), "o-", color=colors[0])
        finish(fig, ax, "sample_size_estimation_error", "Requested verification bits",
               "Mean absolute estimation error (percentage points)")
        fig, ax = new()
        abort(ax, samples, x)
        finish(fig, ax, "sample_size_abort_frequency", "Requested verification bits", "Abort frequency (%)")

    if performance:
        performance.sort(key=lambda row: row["signals"])
        x = values(performance, "signals")
        fig, ax = new()
        ax.plot(x, values(performance, "mean_seconds"), "o-", color=colors[0])
        finish(fig, ax, "transmission_runtime", "Transmitted signals", "Mean end-to-end runtime (s)")
        fig, ax = new()
        ax.plot(x, values(performance, "mean_sifted_bits"), "o-", color=colors[0], label="Retained by sifting")
        ax.plot(x, values(performance, "mean_discarded_bits"), "s:", color=colors[1], label="Discarded by sifting")
        finish(fig, ax, "transmission_bit_counts", "Transmitted signals", "Mean bit count")
    return figures


def save_day7_figures(
    scenarios: list[dict], intensity: list[dict], types: list[dict],
    circuits: dict[str, QuantumCircuit], output_dir: Path,
) -> dict[str, str]:
    """Save measured QBER charts and the actual transpiled circuit examples."""
    paths = {}
    threshold = 100 * scenarios[0]["threshold"]
    labels = [row["scenario"] for row in scenarios]

    def percentages(rows: list[dict], field: str) -> list[float]:
        return [100 * row[field] if row[field] is not None else float("nan") for row in rows]

    def save(fig, ax, name: str, ylabel: str = "Sample QBER (%)") -> None:
        ax.axhline(threshold, linestyle="--", color="tab:red", label=f"{threshold:g}% abort threshold")
        ax.set_ylabel(ylabel)
        ax.grid(axis="y", alpha=0.25)
        ax.legend()
        paths[name] = f"{name}.png"
        fig.savefig(output_dir / paths[name], dpi=160)
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.5), layout="constrained")
    ax.bar(labels, percentages(scenarios, "sample_qber"), label="Observed sample")
    save(fig, ax, "scenario_qber")

    fig, ax = plt.subplots(figsize=(8, 4.5), layout="constrained")
    levels = percentages(intensity, "setting")
    ax.plot(levels, percentages(intensity, "sample_qber"), "o-", label="Observed sample")
    ax.plot(levels, percentages(intensity, "theoretical_expected_error"), "s:",
            label="Model prediction for sifted bits")
    ax.set(xlabel="Gate depolarizing and readout parameters (%)", xticks=levels)
    save(fig, ax, "noise_intensity_qber")

    fig, ax = plt.subplots(figsize=(8, 4.5), layout="constrained")
    for offset, label in zip((-0.25, 0, 0.25), ("Gate only", "Readout only", "Combined"), strict=True):
        rows = [row for row in types if row["scenario"] == label]
        ax.bar([offset, 1 + offset], percentages(rows, "sample_qber"), width=0.24, label=label)
    ax.set(xticks=[0, 1], xticklabels=["2%", "5%"], xlabel="Active noise parameter")
    save(fig, ax, "noise_type_qber")

    fig, ax = plt.subplots(figsize=(8, 4.5), layout="constrained")
    x = range(len(labels))
    ax.bar([i - 0.18 for i in x], percentages(scenarios, "sample_qber"),
           width=0.35, label="Public sample QBER")
    ax.bar([i + 0.18 for i in x], percentages(scenarios, "full_sifted_error_simulator_only"),
           width=0.35, label="Full sifted error (simulator only)")
    ax.set(xticks=list(x), xticklabels=labels)
    save(fig, ax, "sample_vs_full_sifted", "Error rate (%)")

    for name, circuit in circuits.items():
        fig = circuit.draw(output="mpl", fold=-1)
        paths[name] = f"{name}.png"
        fig.savefig(output_dir / paths[name], dpi=160, bbox_inches="tight")
        plt.close(fig)
    return paths


def save_day6_figures(rows: list[dict], output_dir: Path) -> dict[str, str]:
    """Plot the public sample against theory and the private simulator diagnostic."""
    x = [100 * row["interception_probability"] for row in rows]
    sample = [100 * row["sample_qber"] if row["sample_qber"] is not None else None for row in rows]
    threshold = 100 * rows[0]["threshold"]
    paths = {}
    for name, field, label in (
        ("sample_vs_theory", "theoretical_error_rate", "Theoretical error rate"),
        ("sample_vs_full_sifted", "simulator_only_full_sifted_mismatch_rate",
         "Full sifted error rate (simulator only)"),
    ):
        fig, ax = plt.subplots(figsize=(8, 4.5), layout="constrained")
        comparison = [100 * row[field] if row[field] is not None else None for row in rows]
        ax.plot(x, comparison, marker="s", label=label)
        ax.scatter(x, sample, color="tab:orange", zorder=3, label="Public sample QBER")
        ax.axhline(threshold, color="tab:red", linestyle="--", label=f"{threshold:g}% abort threshold")
        ax.set(xlabel="Eve interception probability (%)", ylabel="Bit error rate (%)", xticks=x)
        ax.legend()
        ax.grid(alpha=0.25)
        paths[name] = f"{name}.png"
        fig.savefig(output_dir / paths[name], dpi=160)
        plt.close(fig)

    # The undisclosed count is a size diagnostic even when the audit withholds the bits.
    fig, ax = plt.subplots(figsize=(9, 4.5), layout="constrained")
    for offset, field, label in (
        (-6, "transmitted_signals", "Transmitted"),
        (-2, "sifted_bits", "Sifted"),
        (2, "sample_size", "Disclosed"),
        (6, "remaining_candidate_bits", "Undisclosed candidate bits"),
    ):
        ax.bar([value + offset for value in x], [row[field] for row in rows], width=4, label=label)
    ax.set(xlabel="Eve interception probability (%)", ylabel="Signals or bits", xticks=x)
    ax.legend()
    paths["bit_counts"] = "bit_counts.png"
    fig.savefig(output_dir / paths["bit_counts"], dpi=160)
    plt.close(fig)
    return paths


def save_day5_figures(
    rows: list[dict[str, int | float | None]],
    circuits: dict[str, QuantumCircuit],
    output_dir: Path,
) -> dict[str, str]:
    """Write observed and expected results alongside one signal's circuits."""
    paths = {}
    probabilities = [100 * row["interception_probability"] for row in rows]
    for name, title, ylabel, expected, observed in (
        ("sifted_error_rate", "Sifted bit errors", "Sifted bits in error (%)",
         "expected_mismatch_percent", "observed_mismatch_percent"),
        ("intercepted_counts", "Intercepted signals", "Signal count",
         "expected_intercepted_count", "observed_intercepted_count"),
    ):
        fig, ax = plt.subplots(figsize=(8, 4.5), layout="constrained")
        ax.plot(probabilities, [row[expected] for row in rows], "--", label="Theory")
        ax.scatter(probabilities, [row[observed] for row in rows], label="Observed in Aer")
        ax.set(title=title, xlabel="Configured interception probability (%)", ylabel=ylabel)
        ax.set_xticks(probabilities)
        ax.legend()
        ax.grid(alpha=0.25)
        paths[name] = f"{name}.png"
        fig.savefig(output_dir / paths[name], dpi=160)
        plt.close(fig)

    for name, circuit in circuits.items():
        fig = circuit.draw(output="mpl", fold=-1)
        paths[name] = f"{name}.png"
        fig.savefig(output_dir / paths[name], dpi=160, bbox_inches="tight")
        plt.close(fig)
    return paths


def save_day1_figures(
    counts_by_state: dict[str, dict[str, int]],
    output_dir: Path,
) -> tuple[list[Path], list[Path]]:
    """Save a measured circuit diagram and histogram for each prepared state."""
    circuit_dir = output_dir / "circuits"
    histogram_dir = output_dir / "histograms"
    circuit_dir.mkdir(parents=True, exist_ok=True)
    histogram_dir.mkdir(parents=True, exist_ok=True)

    circuit_paths: list[Path] = []
    histogram_paths: list[Path] = []
    for state in STATES:
        circuit_path = circuit_dir / f"{state.name}.png"
        circuit_figure = build_state_circuit(state.name).draw(output="mpl")
        circuit_figure.savefig(circuit_path, bbox_inches="tight", dpi=160)
        plt.close(circuit_figure)
        circuit_paths.append(circuit_path)

        histogram_path = histogram_dir / f"{state.name}.png"
        histogram_figure = plot_histogram(
            counts_by_state[state.name],
            title=f"{state.ket} measured in the {state.basis} basis",
            figsize=(6, 4),
        )
        histogram_figure.savefig(histogram_path, bbox_inches="tight", dpi=160)
        plt.close(histogram_figure)
        histogram_paths.append(histogram_path)

    return circuit_paths, histogram_paths


def save_alice_figures(
    state_counts: dict[str, int],
    output_dir: Path,
) -> dict[str, object]:
    """Save unmeasured representative circuits and a four-state count chart."""
    circuit_dir = output_dir / "circuits"
    circuit_dir.mkdir(parents=True, exist_ok=True)

    circuit_paths: list[Path] = []
    for state in STATES:
        path = circuit_dir / f"{state.name}_preparation.png"
        figure = prepare_bb84_state(state.name).draw(output="mpl")
        figure.savefig(path, bbox_inches="tight", dpi=160)
        plt.close(figure)
        circuit_paths.append(path)

    chart_path = output_dir / "encoded_state_distribution.png"
    labels = ["|0>", "|1>", "|+>", "|->"]
    counts = [state_counts[state.name] for state in STATES]
    figure, axis = plt.subplots(figsize=(7, 4.5))
    bars = axis.bar(labels, counts, color=["#4C78A8", "#4C78A8", "#F58518", "#F58518"])
    axis.bar_label(bars, padding=3)
    axis.set_title("Alice's 256 Encoded States")
    axis.set_xlabel("Prepared state")
    axis.set_ylabel("Number of qubits")
    axis.set_ylim(0, max(counts, default=0) * 1.18 + 1)
    axis.grid(axis="y", linestyle="--", alpha=0.35)
    figure.tight_layout()
    figure.savefig(chart_path, bbox_inches="tight", dpi=160)
    plt.close(figure)

    return {
        "circuits": circuit_paths,
        "state_distribution": chart_path,
    }


def save_day3_figures(
    experiment_circuits: dict[str, object],
    experiment_counts: dict[str, dict[str, int]],
    accuracy_by_size: dict[str, dict[str, float | int | None]],
    output_dir: Path,
) -> dict[str, object]:
    """Save Bob's eight circuit/count examples and two accuracy charts."""
    circuit_dir = output_dir / "circuits"
    histogram_dir = output_dir / "histograms"
    circuit_dir.mkdir(parents=True, exist_ok=True)
    histogram_dir.mkdir(parents=True, exist_ok=True)

    circuit_paths: list[Path] = []
    histogram_paths: list[Path] = []
    for key, circuit in experiment_circuits.items():
        state_name, basis = key.rsplit("_", maxsplit=1)
        state = next(item for item in STATES if item.name == state_name)
        circuit_path = circuit_dir / f"{key}.png"
        figure = circuit.draw(output="mpl")
        figure.savefig(circuit_path, bbox_inches="tight", dpi=160)
        plt.close(figure)
        circuit_paths.append(circuit_path)

        histogram_path = histogram_dir / f"{key}.png"
        matching_basis = state.basis == basis
        expected_text = (
            f"expected {state.expected_bit} deterministically"
            if matching_basis
            else "about 50/50 in theory"
        )
        figure = plot_histogram(
            experiment_counts[key],
            title=f"{state_name} state measured in {basis} basis ({expected_text})",
            figsize=(6, 4),
        )
        figure.savefig(histogram_path, bbox_inches="tight", dpi=160)
        plt.close(figure)
        histogram_paths.append(histogram_path)

    sizes = [int(size) for size in accuracy_by_size]
    matching = [accuracy_by_size[str(size)]["matching_accuracy_percent"] for size in sizes]
    mismatched = [accuracy_by_size[str(size)]["mismatched_accuracy_percent"] for size in sizes]

    matching_path = output_dir / "matching_basis_accuracy.png"
    figure, axis = plt.subplots(figsize=(7, 4.5))
    axis.plot(sizes, matching, marker="o", label="Observed accuracy")
    axis.axhline(100, color="#54A24B", linestyle="--", label="Ideal expectation: 100%")
    axis.set_title("Matching-Basis Measurement Accuracy")
    axis.set_xlabel("Transmitted signals")
    axis.set_ylabel("Accuracy (%)")
    axis.set_ylim(0, 105)
    axis.set_xticks(sizes)
    axis.grid(axis="y", linestyle="--", alpha=0.35)
    axis.legend()
    figure.tight_layout()
    figure.savefig(matching_path, bbox_inches="tight", dpi=160)
    plt.close(figure)

    mismatched_path = output_dir / "mismatched_basis_accuracy.png"
    figure, axis = plt.subplots(figsize=(7, 4.5))
    axis.plot(sizes, mismatched, marker="o", label="Observed accuracy")
    axis.axhline(50, color="#F58518", linestyle="--", label="Ideal expectation: about 50%")
    axis.set_title("Mismatched-Basis Measurement Accuracy")
    axis.set_xlabel("Transmitted signals")
    axis.set_ylabel("Accuracy (%)")
    axis.set_ylim(0, 100)
    axis.set_xticks(sizes)
    axis.grid(axis="y", linestyle="--", alpha=0.35)
    axis.legend()
    figure.tight_layout()
    figure.savefig(mismatched_path, bbox_inches="tight", dpi=160)
    plt.close(figure)

    return {
        "circuits": circuit_paths,
        "histograms": histogram_paths,
        "matching_accuracy_chart": matching_path,
        "mismatched_accuracy_chart": mismatched_path,
    }


def save_day4_figures(
    size_summaries: list[dict[str, int | float | bool]],
    trial_key_lengths: list[int],
    representative_circuit: object,
    output_dir: Path,
) -> dict[str, Path]:
    """Save transmission/sifting comparisons, trial histogram, and one circuit."""
    output_dir.mkdir(parents=True, exist_ok=True)

    sizes = [int(row["transmitted_bits"]) for row in size_summaries]
    retained = [int(row["retained_bits"]) for row in size_summaries]
    discarded = [int(row["discarded_bits"]) for row in size_summaries]
    efficiency = [float(row["sifting_efficiency_percent"]) for row in size_summaries]

    counts_path = output_dir / "transmitted_retained_discarded.png"
    figure, axis = plt.subplots(figsize=(8, 4.8))
    width = 0.26
    positions = list(range(len(sizes)))
    axis.bar([position - width for position in positions], sizes, width, label="Transmitted")
    axis.bar(positions, retained, width, label="Retained after sifting")
    axis.bar([position + width for position in positions], discarded, width, label="Discarded")
    axis.set_title("Transmitted, Retained, and Discarded Signals")
    axis.set_xlabel("Transmission size (signals)")
    axis.set_ylabel("Number of bits")
    axis.set_xticks(positions, [str(size) for size in sizes])
    axis.grid(axis="y", linestyle="--", alpha=0.35)
    axis.legend()
    figure.tight_layout()
    figure.savefig(counts_path, bbox_inches="tight", dpi=160)
    plt.close(figure)

    efficiency_path = output_dir / "sifting_efficiency.png"
    figure, axis = plt.subplots(figsize=(8, 4.8))
    axis.plot(sizes, efficiency, marker="o", label="Observed efficiency")
    axis.axhline(50, color="#F58518", linestyle="--", label="Theoretical expectation: 50%")
    axis.set_title("Observed Sifting Efficiency vs. Transmission Size")
    axis.set_xlabel("Transmitted signals")
    axis.set_ylabel("Retained (%)")
    axis.set_ylim(0, 100)
    axis.set_xticks(sizes)
    axis.grid(axis="y", linestyle="--", alpha=0.35)
    axis.legend()
    figure.tight_layout()
    figure.savefig(efficiency_path, bbox_inches="tight", dpi=160)
    plt.close(figure)

    trial_path = output_dir / "sifted_key_length_distribution.png"
    figure, axis = plt.subplots(figsize=(8, 4.8))
    minimum, maximum = min(trial_key_lengths), max(trial_key_lengths)
    bins = list(range(minimum - 1, maximum + 2))
    axis.hist(trial_key_lengths, bins=bins, color="#4C78A8", edgecolor="white", align="mid")
    axis.axvline(256, color="#F58518", linestyle="--", label="Theoretical mean: 256 bits")
    axis.set_title("Sifted Key Length Across 20 Independent 512-Signal Sessions")
    axis.set_xlabel("Retained bits")
    axis.set_ylabel("Number of sessions")
    axis.grid(axis="y", linestyle="--", alpha=0.35)
    axis.legend()
    figure.tight_layout()
    figure.savefig(trial_path, bbox_inches="tight", dpi=160)
    plt.close(figure)

    circuit_path = output_dir / "representative_receiver_circuit.png"
    figure = representative_circuit.draw(output="mpl")
    figure.savefig(circuit_path, bbox_inches="tight", dpi=160)
    plt.close(figure)

    return {
        "transmitted_retained_discarded_chart": counts_path,
        "sifting_efficiency_chart": efficiency_path,
        "trial_key_length_histogram": trial_path,
        "representative_receiver_circuit": circuit_path,
    }
