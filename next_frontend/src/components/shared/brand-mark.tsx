import Image from "next/image";

type BrandMarkProps = {
  size?: number;
  className?: string;
};

export function BrandMark({ size = 36, className }: BrandMarkProps) {
  return (
    <Image
      src="/icon0.svg"
      alt=""
      width={size}
      height={size}
      priority
      className={className}
    />
  );
}
