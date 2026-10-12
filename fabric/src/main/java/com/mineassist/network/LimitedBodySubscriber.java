package com.mineassist.network;

import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.util.List;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Flow;

final class LimitedBodySubscriber<T> implements HttpResponse.BodySubscriber<T> {
	private final HttpResponse.BodySubscriber<T> delegate;
	private final long limit;
	private Flow.Subscription subscription;
	private long received;
	private boolean failed;

	LimitedBodySubscriber(HttpResponse.BodySubscriber<T> delegate, long limit) {
		this.delegate = delegate;
		this.limit = limit;
	}

	@Override
	public CompletionStage<T> getBody() {
		return delegate.getBody();
	}

	@Override
	public void onSubscribe(Flow.Subscription value) {
		subscription = value;
		delegate.onSubscribe(value);
	}

	@Override
	public void onNext(List<ByteBuffer> buffers) {
		if (failed) {
			return;
		}
		for (ByteBuffer buffer : buffers) {
			received += buffer.remaining();
		}
		if (received > limit) {
			failed = true;
			subscription.cancel();
			delegate.onError(new BackendRequestException("Backend response is too large"));
			return;
		}
		delegate.onNext(buffers);
	}

	@Override
	public void onError(Throwable error) {
		if (!failed) {
			failed = true;
			delegate.onError(error);
		}
	}

	@Override
	public void onComplete() {
		if (!failed) {
			delegate.onComplete();
		}
	}
}
