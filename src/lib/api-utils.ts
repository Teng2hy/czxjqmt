import { NextResponse } from 'next/server';
import type { ApiResponse } from '@/types';

export function success<T>(data: T, status = 200) {
  return NextResponse.json({ success: true, data } as ApiResponse<T>, { status });
}

export function error(message: string, status = 400) {
  return NextResponse.json({ success: false, error: message } as ApiResponse<never>, { status });
}

export function paginated<T>(data: T[], total: number, page: number, pageSize: number) {
  return NextResponse.json({
    success: true,
    data: { data, total, page, pageSize },
  });
}
