"""Read-only engine address / identification check. No GUI required."""

from argparse import ArgumentParser
from time import monotonic

from consult import ADDRESSES, ENGINE, FORMATS, ROAD, TIMINGS, Interface, ProtocolError


def main(argv=None):
    p = ArgumentParser(description=__doc__)
    p.add_argument("port", help="selected DDL1 adapter, e.g. /dev/ttyUSB0")
    p.add_argument(
        "--address",
        choices=["auto", *[f"{i:02X}" for i in ADDRESSES[ENGINE]]],
        default="auto",
    )
    actions = p.add_mutually_exclusive_group()
    actions.add_argument(
        "--survey", action="store_true", help="Check 40 read registers (Frontier only)"
    )
    actions.add_argument(
        "--samples",
        type=int,
        metavar="N",
        help="Read N RPM and speed frames after ID (1–1000)",
    )
    actions.add_argument(
        "--handshake-only", action="store_true", help="skip the D0 identity read"
    )
    p.add_argument("--format", choices=list(FORMATS), default="Auto")
    p.add_argument(
        "--timing",
        choices=list(TIMINGS.values()),
        help="frontier (ED, 310 ms gaps), paced (280 and 70 ms gaps), sync (stop before paced), burst (0.3)",
    )
    args = p.parse_args(argv)
    if args.samples is not None and not 1 <= args.samples <= 1000:
        p.error("Use 1–1000 samples")
    args.timing = args.timing or ("paced" if args.address == "EF" else "frontier")
    if args.address == "EF" and args.timing == "frontier":
        p.error("Frontier timing uses ED only")
    if args.survey and args.timing != "frontier":
        p.error("Survey requires Frontier timing")
    start = monotonic()

    def trace(msg):
        print(f"{monotonic() - start:7.3f}  {msg}", flush=True)

    try:
        with Interface(
            args.port, ENGINE, trace, frontier=args.timing == "frontier"
        ) as device:
            trace(f"FrontierScope 0.11.1 • {args.port} • 9600 8N1 • {args.address}")
            device.initialize(
                None if args.address == "auto" else int(args.address, 16),
                timing=args.timing,
            )
            if not args.handshake_only:
                try:
                    device.identify(args.format)
                except ProtocolError as exc:
                    trace(f"Handshake succeeded, identification failed • {exc}")
                    return 2
            if args.survey:
                results = dict(device.survey())
                trace(
                    f"{sum(results.values())}/{len(results)} register checks accepted"
                )
            if args.samples:
                device.monitor(mode=ROAD)
                for _ in range(args.samples):
                    d = device.sample()
                    trace(f"{d['rpm']:.1f} rpm   {d['mph']:.1f} mph")
    except (OSError, ProtocolError) as exc:
        trace(f"Stopped • {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
