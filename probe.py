"""Read-only engine address / identification check. No GUI required."""

from argparse import ArgumentParser
from time import monotonic

from consult import ADDRESSES, ENGINE, FORMATS, TIMINGS, Interface, ProtocolError


def main(argv=None):
    p = ArgumentParser(description=__doc__)
    p.add_argument("port", help="selected DDL1 adapter, e.g. /dev/ttyUSB0")
    p.add_argument(
        "--address",
        choices=["auto", *[f"{i:02X}" for i in ADDRESSES[ENGINE]]],
        default="auto",
    )
    p.add_argument(
        "--handshake-only", action="store_true", help="skip the D0 identity read"
    )
    p.add_argument("--format", choices=list(FORMATS), default="Auto")
    p.add_argument(
        "--timing",
        choices=list(TIMINGS.values()),
        default="paced",
        help="paced (280 and 70 ms gaps), sync (stop before paced), burst (0.3)",
    )
    args = p.parse_args(argv)
    start = monotonic()

    def trace(msg):
        print(f"{monotonic() - start:7.3f}  {msg}", flush=True)

    try:
        with Interface(args.port, ENGINE, trace) as device:
            trace(f"FrontierScope 0.4 • {args.port} • 9600 8N1 • {args.address}")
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
    except (OSError, ProtocolError) as exc:
        trace(f"Stopped • {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
