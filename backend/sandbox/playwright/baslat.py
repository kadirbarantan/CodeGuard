"""Kapsayıcının giriş noktası (imaj :4, belge 53; :5, belge 58): `erisim` kipi erisim.py'ye, `ux` kipi ux.py'ye,
diğer kipler (kesif, test) olduğu gibi calistir.py'ye gider. Arayüz ajanının davranışı değişmez."""
import sys

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "erisim":
        import erisim

        sys.exit(erisim.main())
    if len(sys.argv) > 1 and sys.argv[1] == "ux":
        import ux

        sys.exit(ux.main())
    import calistir

    sys.exit(calistir.main())
